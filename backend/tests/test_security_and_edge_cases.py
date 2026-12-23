"""Security hardening, upload edge cases, Topic 3 recomputation, cancellation, and semantic cache tests."""

import pytest
from httpx import AsyncClient

from app.api.v1.endpoints.reports import _resolve_safe_artifact_path
from app.core.config import Settings, get_settings
from app.core.exceptions import PlatformError
from app.database.connection import get_session_factory
from app.models.entities import Experiment, ExperimentRun
from app.services.cache_service import CacheService
from app.services.llm_service import LLMService


def test_report_download_blocks_path_traversal(tmp_path):
    reports_dir = tmp_path / "reports"
    traces_dir = tmp_path / "traces"
    reports_dir.mkdir()
    traces_dir.mkdir()
    safe_file = reports_dir / "ok.csv"
    safe_file.write_text("a,b\n1,2\n", encoding="utf-8")

    outside = tmp_path / "secret.txt"
    outside.write_text("top secret", encoding="utf-8")

    settings = Settings(reports_dir=reports_dir, traces_dir=traces_dir)
    assert _resolve_safe_artifact_path(str(safe_file), settings) == safe_file.resolve()

    with pytest.raises(PlatformError) as exc_info:
        _resolve_safe_artifact_path(str(outside), settings)
    assert exc_info.value.status_code == 403


@pytest.mark.asyncio
async def test_context_upload_valid_and_invalid_grid_json(test_client: AsyncClient):
    # Invalid JSON sizes_json -> 422
    bad_files = {"file": ("doc.txt", b"Release notes filler text.", "text/plain")}
    bad_res = await test_client.post(
        "/api/v1/context/upload",
        files=bad_files,
        data={"sizes_json": "{not-json", "positions_json": "[0.5]"},
    )
    assert bad_res.status_code == 422

    # Valid .txt upload with compact sizes -> 200
    good_files = {"file": ("long_doc.txt", b"System reliability filler text. " * 40, "text/plain")}
    good_res = await test_client.post(
        "/api/v1/context/upload",
        files=good_files,
        data={"sizes_json": "[2000]", "positions_json": "[0.05, 0.5, 0.95]"},
    )
    assert good_res.status_code == 200
    body = good_res.json()
    assert len(body["baseline_results"]) == 3


@pytest.mark.asyncio
async def test_token_run_recomputes_topic3_cost_from_sampling_db(test_client: AsyncClient):
    smp = await test_client.post(
        "/api/v1/sampling/run",
        json={"model": "gpt-4o-mini", "repetitions": 2},
    )
    assert smp.status_code == 200

    tok = await test_client.post(
        "/api/v1/tokens/run",
        json={"model": "gpt-4o-mini", "recompute_topic3_benchmark": True},
    )
    assert tok.status_code == 200
    topic3 = tok.json()["topic3_recomputed"]
    assert topic3 is not None
    assert topic3["total_calls"] == 12
    assert topic3["recomputed_cost_usd"] > 0


@pytest.mark.asyncio
async def test_agent_cancel_running_experiment(test_client: AsyncClient):
    cfg = get_settings()
    factory = get_session_factory(cfg)
    async with factory() as session:
        exp = Experiment(experiment_type="token_accounting", name="Active Run")
        session.add(exp)
        await session.flush()
        run = ExperimentRun(experiment_id=exp.id, status="running", configuration={})
        session.add(run)
        await session.commit()
        run_id = str(run.id)

    res = await test_client.post(f"/api/v1/agents/{run_id}/cancel")
    assert res.status_code == 200
    assert res.json()["cancelled"] is True
    assert res.json()["status"] == "cancelled"

    # Second cancel is a safe no-op
    res2 = await test_client.post(f"/api/v1/agents/{run_id}/cancel")
    assert res2.status_code == 200
    assert res2.json()["cancelled"] is False


@pytest.mark.asyncio
async def test_semantic_cache_false_hit_sensitivity():
    llm = LLMService(Settings(llm_mode="simulated"))
    cache = CacheService(Settings(redis_url="redis://127.0.0.1:6399/15"))

    q_france = "What is the capital of France?"
    q_japan = "What is the capital of Japan?"
    e_france = await llm.get_embedding(q_france)
    e_japan = await llm.get_embedding(q_japan)

    cache.add_semantic("gpt-4o-mini", q_france, e_france, {"content": "Paris"})

    # Strict threshold avoids false hit on distinct country question
    assert cache.search_semantic("gpt-4o-mini", e_japan, threshold=0.92) is None

    # Overly loose threshold causes a false hit ("Paris" returned for Japan!)
    loose_match = cache.search_semantic("gpt-4o-mini", e_japan, threshold=0.40)
    assert loose_match is not None
    assert loose_match["response"]["content"] == "Paris"


@pytest.mark.asyncio
async def test_report_download_reconstructs_from_db_when_disk_file_missing(test_client: AsyncClient):
    from pathlib import Path

    tok = await test_client.post("/api/v1/tokens/run", json={"model": "gpt-4o-mini"})
    assert tok.status_code == 200

    reports_res = await test_client.get("/api/v1/reports")
    assert reports_res.status_code == 200
    token_csv = next(r for r in reports_res.json()["reports"] if r["report_type"] == "token_csv")

    # Simulate ephemeral serverless /tmp cleanup by removing the file from disk
    Path(token_csv["file_path"]).unlink(missing_ok=True)
    assert not Path(token_csv["file_path"]).exists()

    dl = await test_client.get(f"/api/v1/reports/{token_csv['id']}/download")
    assert dl.status_code == 200
    assert "prompt_label,model_name,predicted_tokens" in dl.text
    assert "01_short_greeting" in dl.text
