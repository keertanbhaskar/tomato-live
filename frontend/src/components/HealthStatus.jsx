import { useCallback, useEffect, useState } from "react";
import { getHealth } from "../services/api.js";

const CHECKS = [
  ["database", "Database"],
  ["postgis", "PostGIS"],
  ["redis", "Redis"],
];

export default function HealthStatus() {
  const [report, setReport] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      setReport(await getHealth());
    } catch {
      setReport(null);
      setError("Could not reach the Tomato Live API.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    getHealth()
      .then((next) => {
        if (active) {
          setReport(next);
        }
      })
      .catch(() => {
        if (active) {
          setError("Could not reach the Tomato Live API.");
        }
      })
      .finally(() => {
        if (active) {
          setLoading(false);
        }
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <section className="w-full max-w-xl border border-line bg-panel p-6" aria-labelledby="status-heading">
      <div className="flex items-center justify-between gap-4">
        <h2 id="status-heading" className="text-lg font-medium text-white">
          Platform status
        </h2>
        <button
          type="button"
          onClick={load}
          disabled={loading}
          className="border border-line px-3 py-2 text-sm text-mist disabled:opacity-50"
        >
          {loading ? "Checking" : "Check again"}
        </button>
      </div>
      <div aria-live="polite" className="mt-5">
        {error ? <p role="alert">{error}</p> : null}
        {report ? (
          <ul className="divide-y divide-line">
            {CHECKS.map(([key, label]) => (
              <li key={key} className="flex items-center justify-between gap-4 py-3">
                <span>{label}</span>
                <span className="text-right text-sm text-quiet">{report.checks[key]}</span>
              </li>
            ))}
          </ul>
        ) : null}
      </div>
    </section>
  );
}
