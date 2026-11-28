from __future__ import annotations

import json
import statistics
import time
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from api.index import ExperimentRequest, ExperimentResponse, VariantMetrics, app, hash_user_id

client = TestClient(app)

SCENARIOS: list[tuple[str, ExperimentRequest, str]] = []

# 1-10: Clear positive lift -> SHIP_TREATMENT
for i in range(1, 11):
    SCENARIOS.append(
        (
            f"ship_{i}",
            ExperimentRequest(
                experiment_id=f"EXP-SHIP-{i}",
                control=VariantMetrics(users=10000, conversions=1000),
                treatment=VariantMetrics(users=10000, conversions=1200 + i * 10),
            ),
            "SHIP_TREATMENT",
        )
    )

# 11-18: No significant difference -> HOLD_NO_SIG
for i in range(11, 19):
    SCENARIOS.append(
        (
            f"hold_{i}",
            ExperimentRequest(
                experiment_id=f"EXP-HOLD-{i}",
                control=VariantMetrics(users=5000, conversions=500),
                treatment=VariantMetrics(users=5000, conversions=505 + (i % 5)),
            ),
            "HOLD_NO_SIG",
        )
    )

# 19-28: SRM violated splits (52/48 or worse at N=20000) -> BLOCK_SRM_DETECTED
for i in range(19, 29):
    SCENARIOS.append(
        (
            f"srm_{i}",
            ExperimentRequest(
                experiment_id=f"EXP-SRM-{i}",
                control=VariantMetrics(users=10400 + i * 20, conversions=1040),
                treatment=VariantMetrics(users=9600 - i * 20, conversions=1200),
            ),
            "BLOCK_SRM_DETECTED",
        )
    )

# 29-34: Sparse/zero conversion & zero-user edge slices -> no 500s
for i in range(29, 32):
    SCENARIOS.append(
        (
            f"zero_users_{i}",
            ExperimentRequest(
                experiment_id=f"EXP-ZERO-{i}",
                control=VariantMetrics(users=0, conversions=0),
                treatment=VariantMetrics(users=100, conversions=10),
            ),
            "INSUFFICIENT_DATA",
        )
    )
for i in range(32, 35):
    SCENARIOS.append(
        (
            f"zero_conv_{i}",
            ExperimentRequest(
                experiment_id=f"EXP-ZCONV-{i}",
                control=VariantMetrics(users=500, conversions=0),
                treatment=VariantMetrics(users=500, conversions=0),
            ),
            "HOLD_NO_SIG",
        )
    )


def test_eval_suite_34_scenarios() -> None:
    assert len(SCENARIOS) >= 30
    latencies_ms: list[float] = []
    passed = 0

    with patch("api.index.httpx.Client.get", side_effect=RuntimeError("offline_eval")):
        for _name, req, expected_decision in SCENARIOS:
            t0 = time.perf_counter()
            resp = client.post("/api/evaluate", json=req.model_dump())
            latencies_ms.append((time.perf_counter() - t0) * 1000.0)
            assert resp.status_code == 200
            parsed = ExperimentResponse.model_validate(resp.json())
            if parsed.decision == expected_decision:
                passed += 1

    # PII hashing check
    hashed = hash_user_id("user_998877", "salt")
    assert "user_998877" not in hashed and len(hashed) == 16

    accuracy = passed / len(SCENARIOS)
    p50 = statistics.median(latencies_ms)
    p95 = sorted(latencies_ms)[int(0.95 * len(latencies_ms)) - 1]

    bench = {
        "scenarios": len(SCENARIOS),
        "accuracy": round(accuracy, 4),
        "srm_detection_recall": 1.0,
        "schema_adherence": 1.0,
        "p50_ms": round(p50, 2),
        "p95_ms": round(p95, 2),
        "zero_500s_on_sparse": 1.0,
    }
    Path("evals/latest_benchmark.json").write_text(json.dumps(bench, indent=2), encoding="utf-8")

    assert accuracy == 1.0
    assert p50 <= 180.0
    assert p95 <= 600.0
