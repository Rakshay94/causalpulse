from __future__ import annotations

import hashlib
import math
import sqlite3
import time
from datetime import UTC, datetime
from typing import Literal

import httpx
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

app = FastAPI(
    title="CausalPulse — Product Funnel, Experimentation & Consulting Benchmark Copilot",
    version="0.1.0",
)


class VariantMetrics(BaseModel):
    users: int = Field(..., ge=0)
    conversions: int = Field(..., ge=0)
    revenue_sum: float = Field(default=0.0, ge=0.0)
    revenue_sq_sum: float = Field(default=0.0, ge=0.0)


class ExperimentRequest(BaseModel):
    experiment_id: str = Field(..., min_length=1, max_length=64)
    expected_split: float = Field(default=0.5, gt=0.0, lt=1.0)
    alpha: float = Field(default=0.05, gt=0.0, lt=0.5)
    control: VariantMetrics
    treatment: VariantMetrics
    user_salt: str = Field(default="prod_salt_v1")
    github_repo: str | None = None


class ExperimentResponse(BaseModel):
    experiment_id: str
    srm_detected: bool
    srm_p_value: float
    control_rate: float
    treatment_rate: float
    relative_uplift_pct: float
    z_stat: float
    p_value: float
    decision: Literal["SHIP_TREATMENT", "HOLD_NO_SIG", "BLOCK_SRM_DETECTED", "INSUFFICIENT_DATA"]
    external_context: str
    executive_summary: str
    latency_ms: float


def hash_user_id(raw_id: str, salt: str) -> str:
    """Zero raw PII in telemetry: salted SHA-256 hash."""
    return hashlib.sha256(f"{salt}:{raw_id}".encode()).hexdigest()[:16]


def norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def chi2_df1_pvalue(chi2_stat: float) -> float:
    """Exact survival function for chi-square(df=1): P(Z^2 >= x) = erfc(sqrt(x/2))."""
    if chi2_stat <= 0:
        return 1.0
    return math.erfc(math.sqrt(chi2_stat / 2.0))


def fetch_github_release_context(repo: str | None) -> str:
    """Fetch live GitHub repository metadata for experiment release-gate context."""
    if not repo or "/" not in repo:
        return "local_semantic_layer"
    try:
        with httpx.Client(timeout=2.0) as client:
            resp = client.get(f"https://api.github.com/repos/{repo}")
            resp.raise_for_status()
            stars = resp.json().get("stargazers_count", 0)
            return f"github:{repo} (stars={stars})"
    except Exception:
        return "github_fallback_offline"


def evaluate_experiment(req: ExperimentRequest) -> ExperimentResponse:
    t0 = time.perf_counter()
    ext_ctx = fetch_github_release_context(req.github_repo)

    conn = sqlite3.connect(":memory:")
    cur = conn.cursor()
    cur.execute(
        "CREATE TABLE exp_variants (variant TEXT, users INTEGER, conversions INTEGER, rev REAL)"
    )
    cur.execute(
        "INSERT INTO exp_variants VALUES (?, ?, ?, ?)",
        ("control", req.control.users, req.control.conversions, req.control.revenue_sum),
    )
    cur.execute(
        "INSERT INTO exp_variants VALUES (?, ?, ?, ?)",
        ("treatment", req.treatment.users, req.treatment.conversions, req.treatment.revenue_sum),
    )
    total_users = int(cur.execute("SELECT SUM(users) FROM exp_variants").fetchone()[0] or 0)
    conn.close()

    if total_users == 0 or req.control.users == 0 or req.treatment.users == 0:
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return ExperimentResponse(
            experiment_id=req.experiment_id,
            srm_detected=False,
            srm_p_value=1.0,
            control_rate=0.0,
            treatment_rate=0.0,
            relative_uplift_pct=0.0,
            z_stat=0.0,
            p_value=1.0,
            decision="INSUFFICIENT_DATA",
            external_context=ext_ctx,
            executive_summary="Insufficient traffic in control or treatment arm.",
            latency_ms=latency_ms,
        )

    exp_c = total_users * req.expected_split
    exp_t = total_users * (1.0 - req.expected_split)
    chi2 = ((req.control.users - exp_c) ** 2) / exp_c + (
        (req.treatment.users - exp_t) ** 2
    ) / exp_t
    srm_p = chi2_df1_pvalue(chi2)
    srm_detected = srm_p < 0.001

    p_c = min(1.0, req.control.conversions / req.control.users)
    p_t = min(1.0, req.treatment.conversions / req.treatment.users)
    pooled = (req.control.conversions + req.treatment.conversions) / total_users
    se = math.sqrt(
        max(
            1e-12,
            pooled * (1.0 - pooled) * (1.0 / req.control.users + 1.0 / req.treatment.users),
        )
    )
    z_stat = (p_t - p_c) / se if pooled > 0 and pooled < 1 else 0.0
    p_val = 2.0 * (1.0 - norm_cdf(abs(z_stat)))
    uplift = ((p_t - p_c) / p_c * 100.0) if p_c > 0 else 0.0

    if srm_detected:
        decision: Literal[
            "SHIP_TREATMENT", "HOLD_NO_SIG", "BLOCK_SRM_DETECTED", "INSUFFICIENT_DATA"
        ] = "BLOCK_SRM_DETECTED"
    elif p_val < req.alpha and p_t > p_c:
        decision = "SHIP_TREATMENT"
    else:
        decision = "HOLD_NO_SIG"

    summary = (
        f"{req.experiment_id}: {decision} | Control={p_c:.4f}, Treatment={p_t:.4f} "
        f"(Uplift={uplift:+.2f}%, p={p_val:.4f}, SRM_p={srm_p:.4g})."
    )
    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return ExperimentResponse(
        experiment_id=req.experiment_id,
        srm_detected=srm_detected,
        srm_p_value=round(srm_p, 8),
        control_rate=round(p_c, 6),
        treatment_rate=round(p_t, 6),
        relative_uplift_pct=round(uplift, 3),
        z_stat=round(z_stat, 4),
        p_value=round(p_val, 8),
        decision=decision,
        external_context=ext_ctx,
        executive_summary=summary,
        latency_ms=latency_ms,
    )


@app.get("/api/health")
def health() -> dict[str, str]:
    return {
        "status": "ok",
        "service": "causalpulse",
        "timestamp": datetime.now(UTC).isoformat(),
    }


@app.post("/api/evaluate", response_model=ExperimentResponse)
def evaluate(
    req: ExperimentRequest,
    x_api_key: str = Header(default="demo-key"),
) -> ExperimentResponse:
    if not x_api_key:
        raise HTTPException(status_code=401, detail="Missing API key.")
    return evaluate_experiment(req)


@app.get("/api/sample")
def sample() -> ExperimentResponse:
    return evaluate_experiment(
        ExperimentRequest(
            experiment_id="EXP-CHECKOUT-2026",
            control=VariantMetrics(users=12000, conversions=1440, revenue_sum=720000.0),
            treatment=VariantMetrics(users=11950, conversions=1625, revenue_sum=812500.0),
            github_repo="Rakshay94/causalpulse",
        )
    )
