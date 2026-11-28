# Security Policy — CausalPulse

## Architecture Boundaries
- **Zero Raw PII Telemetry:** `hash_user_id()` enforces salted SHA-256 hashing of user identifiers at ingest.
- **Parameterized Semantic SQL:** Experiment variant aggregations run in isolated per-request SQLite instances with bound parameters.

## Authentication & RBAC
- `/api/evaluate` requires `X-Api-Key` header validation; empty or missing keys return `HTTP 401`.

## Secrets Management & Injection Mitigations
- No hardcoded secrets or tokens in source control.
- Strict Pydantic numeric bounds prevent division-by-zero or malformed metric expression injection.

## Dependency & Static Scanning
- `ruff check .` | `tsc --noEmit` | `pytest evals/` (34 golden scenarios)

## Vulnerability Disclosure
Report security issues privately to `rakshaysingh5@gmail.com` or via GitHub Private Vulnerability Reporting on `Rakshay94/causalpulse` (48h triage SLA).
