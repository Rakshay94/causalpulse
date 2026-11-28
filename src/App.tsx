import { useEffect, useState } from "react";
import { ExperimentResponse, ExperimentResponseSchema } from "./schemas";

export function App() {
  const [data, setData] = useState<ExperimentResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadSample = async () => {
    setError(null);
    try {
      const res = await fetch("/api/sample");
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      setData(ExperimentResponseSchema.parse(await res.json()));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load");
    }
  };

  useEffect(() => { void loadSample(); }, []);

  return (
    <main style={{ maxWidth: 960, margin: "0 auto", padding: 24 }}>
      <header style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 24 }}>
        <div>
          <h1 style={{ margin: 0, fontSize: 24 }}>CausalPulse — Experimentation & SRM Gate Copilot</h1>
          <p style={{ margin: "6px 0 0", color: "#94a3b8" }}>
            Python Chi-Square SRM + Z-Test Engine | GitHub Release Context | TypeScript + Zod
          </p>
        </div>
        <button onClick={loadSample} style={{ padding: "10px 16px", background: "#8b5cf6", color: "#fff", border: 0, borderRadius: 8, cursor: "pointer" }}>
          Re-evaluate Experiment
        </button>
      </header>
      {error && <div style={{ padding: 12, background: "#7f1d1d", borderRadius: 8 }}>{error}</div>}
      {data && (
        <section style={{ background: "#1e293b", borderRadius: 8, padding: 20 }}>
          <div style={{ fontSize: 18, fontWeight: 700, marginBottom: 12 }}>{data.executive_summary}</div>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: 12 }}>
            <div style={{ padding: 12, background: "#0f172a", borderRadius: 6 }}>
              <div style={{ fontSize: 12, color: "#94a3b8" }}>Decision</div>
              <div style={{ fontSize: 16, fontWeight: 700, color: "#4ade80" }}>{data.decision}</div>
            </div>
            <div style={{ padding: 12, background: "#0f172a", borderRadius: 6 }}>
              <div style={{ fontSize: 12, color: "#94a3b8" }}>Relative Uplift</div>
              <div style={{ fontSize: 16, fontWeight: 700 }}>{data.relative_uplift_pct}%</div>
            </div>
            <div style={{ padding: 12, background: "#0f172a", borderRadius: 6 }}>
              <div style={{ fontSize: 12, color: "#94a3b8" }}>SRM Detected</div>
              <div style={{ fontSize: 16, fontWeight: 700 }}>{data.srm_detected ? "YES (BLOCK)" : "NO (PASS)"}</div>
            </div>
            <div style={{ padding: 12, background: "#0f172a", borderRadius: 6 }}>
              <div style={{ fontSize: 12, color: "#94a3b8" }}>Context & Latency</div>
              <div style={{ fontSize: 13 }}>{data.external_context} ({data.latency_ms}ms)</div>
            </div>
          </div>
        </section>
      )}
    </main>
  );
}
