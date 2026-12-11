import { useState } from "react";
import { type ApiCall, type RoutingResult } from "./api";
import { Field } from "./components";
import { money } from "./format";

type Props = {
  base: string;
  taskId: string;
  call: ApiCall;
  choose: (connectionId: string, agentId: string) => void;
};

export default function RunRouting({ base, taskId, call, choose }: Props) {
  const [result, setResult] = useState<RoutingResult | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [input, setInput] = useState(16000);
  const [output, setOutput] = useState(2048);
  async function recommend() {
    setError("");
    setBusy(true);
    setResult(null);
    try {
      setResult(
        await call<RoutingResult>(`${base}/tasks/${taskId}/routing`, {
          estimated_input_tokens: input,
          estimated_output_tokens: output,
        }),
      );
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <details className="routing-options">
      <summary>Compare eligible agents</summary>
      <p className="form-help">
        Uses task capabilities, complexity and preference set in Control →
        Orchestration. Estimates cover one call; run caps remain separate.
      </p>
      <div className="form-columns">
        <Field label="Estimated input tokens">
          <input
            type="number"
            min={1}
            max={1000000}
            value={input}
            onChange={(e) => {
              setInput(Number(e.target.value));
              setResult(null);
            }}
          />
        </Field>
        <Field label="Estimated output tokens">
          <input
            type="number"
            min={1}
            max={16000}
            value={output}
            onChange={(e) => {
              setOutput(Number(e.target.value));
              setResult(null);
            }}
          />
        </Field>
      </div>
      <button
        type="button"
        className="button secondary"
        disabled={busy || !taskId}
        onClick={() => void recommend()}
      >
        {busy ? "Comparing…" : "Recommend an agent"}
      </button>
      {error && (
        <p className="alert error" role="alert">
          {error}
        </p>
      )}
      {result && (
        <div className="routing-results">
          <p className="form-help">
            Preference: {result.policy.preference}. Unreserved task budget:{" "}
            {money(result.budget_remaining_usd)}.
          </p>
          {!result.candidates.length && (
            <p className="form-help">
              Enroll an agent and configure a matching API connection first.
            </p>
          )}
          {result.candidates.map((candidate) => (
            <div
              className="routing-candidate"
              key={`${candidate.agent_id}:${candidate.connection_id}`}
            >
              <strong>
                {candidate.agent_name} · {candidate.model || candidate.provider}
              </strong>
              <p>
                {candidate.estimated_call_usd === null
                  ? "External identity"
                  : `${candidate.estimated_call_usd.toFixed(6)} USD / estimated call`}
                {candidate.score !== null &&
                  ` · score ${candidate.score.toFixed(3)}`}
              </p>
              {candidate.observations && (
                <p>
                  {candidate.observations.samples} owner-reviewed outcome(s) ·{" "}
                  {candidate.observations.accepted} accepted /{" "}
                  {candidate.observations.rejected} rejected ·{" "}
                  {candidate.observations.mean_run_seconds === null
                    ? "duration unknown"
                    : `${candidate.observations.mean_run_seconds.toFixed(1)}s observed mean run duration`}
                </p>
              )}
              {!!candidate.reasons.length && (
                <p>{candidate.reasons.join(". ")}</p>
              )}
              {candidate.eligible && candidate.connection_id && (
                <button
                  type="button"
                  className="button secondary"
                  onClick={() =>
                    choose(candidate.connection_id!, candidate.agent_id)
                  }
                >
                  Use this agent
                </button>
              )}
            </div>
          ))}
          <p className="form-help">{result.notice}</p>
        </div>
      )}
    </details>
  );
}
