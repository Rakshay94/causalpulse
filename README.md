# CausalPulse — Product Funnel, Experimentation & Consulting Benchmark Copilot

- **Live App:** https://causalpulse.vercel.app
- **Live Health Check:** https://causalpulse.vercel.app/api/health
- **Security Policy:** [SECURITY.md](./SECURITY.md)

## Problem Solved
Biased A/B tests (Sample Ratio Mismatch, peeking), inconsistent KPI definitions across teams, and slow executive consulting benchmark readouts.

## Architecture
```mermaid
flowchart LR
  UI["TypeScript + React + Zod Client"] -->|"/api/evaluate (X-Api-Key)"| API["FastAPI Python Engine"]
  API -->|"Chi-Square SRM Gate (p < 0.001)"| SRM["Sample Ratio Mismatch Guard"]
  API -->|"Two-Sample Z-Test & Uplift"| STAT["Experiment Decision Engine"]
  API -->|"Live Repo Metadata + Fallback"| GH["GitHub REST API"]
```

## Measured `/evals` Benchmarks (`pytest evals/`, 34 Golden Scenarios)
| Metric | Measured Result | Gate Threshold |
|---|---|---|
| Scenarios Evaluated | `34` | `>= 30` |
| Decision Accuracy | `100.0%` (`1.0`) | `100.0%` |
| SRM Detection Recall | `100.0%` (`1.0`) | `100.0%` |
| Schema Adherence & Sparse-Slice Safety | `100.0%` (`1.0`) | `100.0%` |
| Latency `p50` / `p95` | `8.73 ms` / `10.6 ms` | `<= 180 ms` / `<= 600 ms` |
| Static & Secret Checks | `ruff`, `tsc --noEmit`, `0` secrets | `0` errors |
