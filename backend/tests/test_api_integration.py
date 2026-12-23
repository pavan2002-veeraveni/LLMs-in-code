"""End-to-end API integration tests verifying all 5 modules, persistence, monitoring, and reports."""

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_health_and_settings_endpoints(test_client: AsyncClient):
    res = await test_client.get("/api/v1/health")
    assert res.status_code == 200
    body = res.json()
    assert body["database"] == "connected"
    assert body["provider_mode"] == "simulated"

    s_res = await test_client.get("/api/v1/settings")
    assert s_res.status_code == 200
    assert s_res.json()["small_model"] == "gpt-4o-mini"


@pytest.mark.asyncio
async def test_full_platform_workflows_and_persistence(test_client: AsyncClient):
    # 1. Estimate tokens + run 20-prompt token benchmark
    est_res = await test_client.post(
        "/api/v1/tokens/estimate",
        json={"model": "gpt-4o-mini", "user_prompt": "Test prompt for token estimate", "max_output_tokens": 150},
    )
    assert est_res.status_code == 200
    assert est_res.json()["predicted_input_tokens"] > 0

    tok_res = await test_client.post("/api/v1/tokens/run", json={"model": "gpt-4o-mini"})
    assert tok_res.status_code == 200
    tok_body = tok_res.json()
    assert len(tok_body["rows"]) == 20
    assert tok_body["mean_error_pct"] <= 2.0
    tok_get = await test_client.get(f"/api/v1/tokens/results/{tok_body['run_id']}")
    assert tok_get.status_code == 200
    assert len(tok_get.json()["rows"]) == 20

    # 2. Context 4x3 experiment (reduced sizes for fast test execution, full grid tested separately)
    ctx_res = await test_client.post(
        "/api/v1/context/run",
        json={
            "model": "gpt-4o-mini",
            "sizes": [2000, 8000, 32000],
            "positions": [0.05, 0.5, 0.95],
            "run_sliding_window": True,
            "run_map_reduce": True,
        },
    )
    assert ctx_res.status_code == 200
    ctx_body = ctx_res.json()
    assert len(ctx_body["baseline_results"]) == 9
    assert ctx_body["sliding_window_accuracy_at_max"] >= 0.9

    # 3. Sampling sweep (reduced repetitions for speed; full 6x20 tested in script)
    smp_res = await test_client.post(
        "/api/v1/sampling/run",
        json={"model": "gpt-4o-mini", "repetitions": 4},
    )
    assert smp_res.status_code == 200
    assert len(smp_res.json()["results"]) == 6

    # 4. Native parallel tool calling
    tool_res = await test_client.post(
        "/api/v1/tools/run",
        json={"goal": "Get the weather in Chennai and convert 250 USD into INR."},
    )
    assert tool_res.status_code == 200
    tool_body = tool_res.json()
    assert tool_body["parallel_batch_detected"] is True
    assert len(tool_body["tool_calls"]) == 2
    trace_get = await test_client.get(f"/api/v1/tools/traces/{tool_body['run_id']}")
    assert trace_get.status_code == 200
    assert len(trace_get.json()["tool_calls"]) == 2

    # 5. Cost optimisation 100-request workload
    opt_res = await test_client.post(
        "/api/v1/optimisation/run",
        json={"workload_size": 100},
    )
    assert opt_res.status_code == 200
    opt_body = opt_res.json()
    assert opt_body["hits"] > 0
    assert opt_body["savings_pct"] > 50.0
    assert opt_body["optimised_accuracy"] >= opt_body["baseline_accuracy"]

    # 6. Dashboard aggregates, Agent Monitor, and Reports
    dash_res = await test_client.get("/api/v1/dashboard/metrics")
    assert dash_res.status_code == 200
    dash = dash_res.json()
    assert dash["total_experiments"] == 5
    assert dash["completed_experiments"] == 5
    assert dash["total_tokens"] > 0

    agents_res = await test_client.get("/api/v1/agents/status")
    assert agents_res.status_code == 200
    runs = agents_res.json()["runs"]
    assert len(runs) == 5

    logs_res = await test_client.get(f"/api/v1/agents/{runs[0]['run_id']}/logs")
    assert logs_res.status_code == 200
    assert len(logs_res.json()["logs"]) >= 3

    reports_res = await test_client.get("/api/v1/reports")
    assert reports_res.status_code == 200
    reports = reports_res.json()["reports"]
    assert len(reports) >= 6

    dl_res = await test_client.get(f"/api/v1/reports/{reports[0]['id']}/download")
    assert dl_res.status_code == 200


@pytest.mark.asyncio
async def test_upload_validation_rejects_bad_extension(test_client: AsyncClient):
    files = {"file": ("malware.exe", b"not allowed", "application/octet-stream")}
    res = await test_client.post("/api/v1/context/upload", files=files)
    assert res.status_code == 422
