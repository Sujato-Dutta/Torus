import { useEffect, useState } from "react";

/** Authenticated fetch stream: bearer tokens never appear in URLs. Polling remains a fallback. */
export function useProjectEvents(
  projectId: string,
  token: string,
  enabled: boolean,
  invalidate: () => void,
) {
  const [live, setLive] = useState(false);
  useEffect(() => {
    if (!enabled || !projectId) return;
    const controller = new AbortController();
    let cursor = 0;
    let pending: ReturnType<typeof setTimeout> | undefined;
    const notify = () => {
      clearTimeout(pending);
      pending = setTimeout(invalidate, 200);
    };
    const connect = async () => {
      while (!controller.signal.aborted) {
        try {
          const response = await fetch(
            `/api/projects/${projectId}/stream?after=${cursor}`,
            {
              headers: { Authorization: `Bearer ${token}` },
              signal: controller.signal,
            },
          );
          if (!response.ok || !response.body)
            throw new Error("Stream unavailable");
          setLive(true);
          const reader = response.body.getReader();
          const decoder = new TextDecoder();
          let buffered = "";
          while (!controller.signal.aborted) {
            const chunk = await reader.read();
            if (chunk.done) break;
            buffered += decoder.decode(chunk.value, { stream: true });
            const blocks = buffered.split("\n\n");
            buffered = blocks.pop() || "";
            for (const block of blocks) {
              const line = block
                .split("\n")
                .find((value) => value.startsWith("data: "));
              if (!line) continue;
              const event = JSON.parse(line.slice(6)) as { sequence: number };
              cursor = Math.max(cursor, event.sequence);
              notify();
            }
          }
        } catch {
          /* A disconnected stream never disables the ordinary API. */
        }
        setLive(false);
        if (!controller.signal.aborted)
          await new Promise((resolve) => setTimeout(resolve, 2500));
      }
    };
    void connect();
    return () => {
      controller.abort();
      clearTimeout(pending);
      setLive(false);
    };
  }, [projectId, token, enabled, invalidate]);
  return live;
}
