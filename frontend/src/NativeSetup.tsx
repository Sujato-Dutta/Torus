import { useEffect, useState } from "react";
import { type ApiCall, type NativeStatus } from "./api";
import { Status } from "./components";

export default function NativeSetup({ call }: { call: ApiCall }) {
  const [items, setItems] = useState<NativeStatus[]>([]);
  const [error, setError] = useState("");
  const [refresh, setRefresh] = useState(0);
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    let current = true;
    setLoading(true);
    setError("");
    call<NativeStatus[]>(`/native-status${refresh ? "?refresh=true" : ""}`)
      .then((items) => {
        if (current) setItems(items);
      })
      .catch((reason) => {
        if (current) setError((reason as Error).message);
      })
      .finally(() => {
        if (current) setLoading(false);
      });
    return () => {
      current = false;
    };
  }, [call, refresh]);
  return (
    <section className="panel settings-panel">
      <div className="panel-heading">
        <div>
          <h2>Native coding-agent setup</h2>
          <p>
            Constrained native harnesses propose actions; Torus tools execute
            them in Docker.
          </p>
        </div>
        <button
          className="button secondary"
          disabled={loading}
          onClick={() => setRefresh((value) => value + 1)}
        >
          {loading ? "Checking…" : "Refresh setup"}
        </button>
      </div>
      <p className="form-help">
        Uses separately configured API keys and explicit model IDs. Existing CLI
        logins, subscription sessions and private native histories are not
        imported. Native output and SDK budget limits are advisory; actual
        internal usage can exceed estimates. Each native start requires
        acknowledgement.
      </p>
      {error && (
        <p className="alert error" role="alert">
          {error}
        </p>
      )}
      {items.map((item) => (
        <div className="connection-row" key={item.provider}>
          <div>
            <strong>{item.integration}</strong>
            <small>{item.setup}</small>
          </div>
          <Status value={item.available ? "ready" : "unavailable"} />
        </div>
      ))}
    </section>
  );
}
