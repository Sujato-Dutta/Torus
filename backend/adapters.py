"""Official provider APIs; native messages stay private to a single run."""

import json
from dataclasses import dataclass
from typing import Protocol


@dataclass
class Turn:
    text: str
    calls: list[dict]
    state: dict
    input_tokens: int
    output_tokens: int
    usage_known: bool = True
    error: str | None = None


class RuntimeAdapter(Protocol):
    def turn(self, *, model: str, prompt: str, state: dict, tools: list, max_output_tokens: int) -> Turn: ...
    def results(self, state: dict, results: list[dict]) -> dict: ...
    def close(self) -> None: ...


def plain(value):
    return value.model_dump(mode="json", exclude_none=True)


class OpenAIAdapter:
    def __init__(self, key):
        from openai import OpenAI
        self.client = OpenAI(api_key=key, base_url="https://api.openai.com/v1", timeout=90, max_retries=0)

    def turn(self, *, model, prompt, state, tools, max_output_tokens):
        history = list(state.get("history", [{"role": "user", "content": prompt}]))
        response = self.client.responses.create(model=model, input=history,
            tools=[{"type": "function", **t, "strict": True} for t in tools], max_output_tokens=max_output_tokens,
            store=False, instructions=prompt, include=["reasoning.encrypted_content"])
        history.extend(plain(item) for item in response.output)
        calls = [{"id": item.call_id, "name": item.name, "arguments": json.loads(item.arguments)}
                 for item in response.output if item.type == "function_call"]
        usage = response.usage
        return Turn(response.output_text or "", calls, {"history": history}, usage.input_tokens if usage else 0,
                    usage.output_tokens if usage else 0, bool(usage))

    def results(self, state, results):
        return {"history": [*state["history"], *[{"type": "function_call_output", "call_id": r["id"],
            "output": json.dumps(r["result"])} for r in results]]}

    def close(self):
        self.client.close()


class AnthropicAdapter:
    def __init__(self, key):
        from anthropic import Anthropic
        self.client = Anthropic(api_key=key, base_url="https://api.anthropic.com", timeout=90, max_retries=0)

    def turn(self, *, model, prompt, state, tools, max_output_tokens):
        history = list(state.get("history", [{"role": "user", "content": prompt}]))
        response = self.client.messages.create(model=model, max_tokens=max_output_tokens, messages=history, system=prompt,
            tools=[{"name": t["name"], "description": t["description"], "input_schema": t["parameters"]} for t in tools])
        history.append({"role": "assistant", "content": [plain(item) for item in response.content]})
        text = "\n".join(item.text for item in response.content if item.type == "text")
        calls = [{"id": item.id, "name": item.name, "arguments": item.input} for item in response.content if item.type == "tool_use"]
        incoming = response.usage.input_tokens + (getattr(response.usage, "cache_creation_input_tokens", 0) or 0) + (getattr(response.usage, "cache_read_input_tokens", 0) or 0)
        return Turn(text, calls, {"history": history}, incoming, response.usage.output_tokens)

    def results(self, state, results):
        return {"history": [*state["history"], {"role": "user", "content": [{"type": "tool_result", "tool_use_id": r["id"],
            "content": json.dumps(r["result"]), "is_error": "error" in r["result"]} for r in results]}]}

    def close(self):
        self.client.close()


class GeminiAdapter:
    def __init__(self, key):
        from google import genai
        from google.genai import types
        self.client = genai.Client(api_key=key, vertexai=False, http_options=types.HttpOptions(timeout=90000,
            base_url="https://generativelanguage.googleapis.com",
            retry_options=types.HttpRetryOptions(attempts=1)))

    def turn(self, *, model, prompt, state, tools, max_output_tokens):
        kwargs = {"model": model, "input": state.get("input", prompt),
                  "tools": [{"type": "function", **t} for t in tools],
                  "generation_config": {"max_output_tokens": max_output_tokens}, "system_instruction": prompt}
        if state.get("previous_interaction_id"):
            kwargs["previous_interaction_id"] = state["previous_interaction_id"]
        response = self.client.interactions.create(**kwargs)
        calls = [{"id": step.id, "name": step.name, "arguments": step.arguments}
                 for step in response.steps if step.type == "function_call"]
        usage = getattr(response, "usage", None)
        incoming = getattr(usage, "total_input_tokens", None) if usage else None
        outgoing = getattr(usage, "total_output_tokens", None) if usage else None
        thoughts = getattr(usage, "total_thought_tokens", 0) if usage else 0
        if outgoing is not None:
            outgoing += thoughts or 0
        return Turn(response.output_text or "", calls, {"previous_interaction_id": response.id}, incoming or 0, outgoing or 0,
                    incoming is not None and outgoing is not None)

    def results(self, state, results):
        return {**state, "input": [{"type": "function_result", "name": r["name"], "call_id": r["id"],
            "result": [{"type": "text", "text": json.dumps(r["result"])}]} for r in results]}

    def close(self):
        self.client.close()


def adapter(provider, key):
    if provider in ("codex", "claude"):
        from .native import NativeAdapter
        return NativeAdapter(provider, key)
    factories = {"openai": OpenAIAdapter, "anthropic": AnthropicAdapter, "gemini": GeminiAdapter}
    if provider not in factories:
        raise ValueError("Select an API-backed connection for managed execution")
    return factories[provider](key)


PROVIDERS = [
    {"id": "openai", "name": "OpenAI API", "integration": "Official Responses API", "execution_available": True},
    {"id": "anthropic", "name": "Anthropic API", "integration": "Official Messages API", "execution_available": True},
    {"id": "gemini", "name": "Gemini API", "integration": "Official Interactions API", "execution_available": True},
    {"id": "codex", "name": "Codex App Server", "integration": "Constrained native process / explicit OpenAI API key, or external MCP", "execution_available": True},
    {"id": "claude", "name": "Claude Code Agent SDK", "integration": "Constrained native process / explicit Anthropic API key, or external MCP", "execution_available": True},
    {"id": "local", "name": "Local / external agent", "integration": "Scoped Torus HTTP API", "execution_available": False},
]
