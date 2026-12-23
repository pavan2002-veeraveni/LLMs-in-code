"""Unit tests covering token accounting, context haystack/windowing, sampling, tools, and cache/routing."""

import json
import pytest

from app.core.config import Settings
from app.services.cache_service import CacheService
from app.services.context_service import DEFAULT_FILLER, ContextService
from app.services.llm_service import LLMService
from app.services.routing_service import RoutingPolicy, RoutingService
from app.services.sampling_service import SamplingService
from app.services.token_service import DEFAULT_20_PROMPTS, TokenService
from app.services.tool_service import ToolRegistry, ToolService
from app.utils.pricing import compute_cost_usd, get_encoding_for_model


@pytest.mark.asyncio
async def test_token_estimation_and_error_formula():
    llm = LLMService(Settings(llm_mode="simulated"))
    svc = TokenService(llm)
    est = svc.estimate("gpt-4o-mini", "You are concise.", "Count these tokens.", max_output_tokens=300)
    assert est.predicted_input_tokens > 0
    assert est.estimated_total_cost_usd > 0

    errors = []
    for item in DEFAULT_20_PROMPTS:
        row = await svc.evaluate_prompt(item, model="gpt-4o-mini", max_output_tokens=200)
        assert row.actual_tokens > 0
        expected_err = round(abs(row.predicted_tokens - row.actual_tokens) / row.actual_tokens * 100.0, 2)
        assert row.error_pct == expected_err
        errors.append(row.error_pct)
    assert sum(errors) / len(errors) <= 2.0


def test_cost_calculation_precision():
    # gpt-4o-mini: $0.15/1M in, $0.60/1M out
    cost = compute_cost_usd("gpt-4o-mini", 1_000_000, 1_000_000)
    assert float(cost) == pytest.approx(0.75, rel=1e-6)


@pytest.mark.asyncio
async def test_context_token_aware_haystack_and_sliding_window():
    llm = LLMService(Settings(llm_mode="simulated"))
    ctx_svc = ContextService(llm)
    needle = "The internal build code for release 7 is ORCHID-4417."
    text, actual_tokens = ctx_svc.build_token_aware_haystack(
        DEFAULT_FILLER, target_tokens=8000, position=0.5, needle=needle, model="gpt-4o-mini"
    )
    enc = get_encoding_for_model("gpt-4o-mini")
    encoded_len = len(enc.encode(text))
    assert abs(encoded_len - 8000) <= 10
    assert abs(actual_tokens - encoded_len) <= 2
    assert needle in text

    # Baseline at 100k middle should fail due to truncation + lost-in-middle
    large_text, large_tokens = ctx_svc.build_token_aware_haystack(
        DEFAULT_FILLER, target_tokens=100_000, position=0.5, needle=needle, model="gpt-4o-mini"
    )
    base_cell, *_ = await ctx_svc.probe_baseline(
        large_text, large_tokens, 0.5, "What is the internal build code for release 7?", "ORCHID-4417", "gpt-4o-mini", 24_000
    )
    assert base_cell.truncated is True
    assert base_cell.retrieval_success is False

    # Sliding window at 100k should recover the needle (>90%)
    sw_cell, *_ = await ctx_svc.probe_sliding_window(
        large_text, large_tokens, 0.5, "What is the internal build code for release 7?", "ORCHID-4417", "gpt-4o-mini", 4000, 400, 24_000
    )
    assert sw_cell.retrieval_success is True
    assert sw_cell.accuracy == 1.0


@pytest.mark.asyncio
async def test_sampling_calculations():
    llm = LLMService(Settings(llm_mode="simulated"))
    svc = SamplingService(llm)
    summary_det, *_ = await svc.evaluate_configuration(
        model="gpt-4o-mini",
        temperature=0.0,
        top_p=1.0,
        repetitions=10,
        diversity_prompt="List exactly three risks of autonomous agents, as a comma-separated line.",
        objective_prompt="Compute 10M tokens at $0.15/1M in cents. Answer as an integer.",
        expected_objective_answer="150",
    )
    assert summary_det.unique_outputs == 1
    assert summary_det.modal_share == 1.0
    assert summary_det.accuracy == 1.0

    summary_hot, *_ = await svc.evaluate_configuration(
        model="gpt-4o-mini",
        temperature=1.2,
        top_p=1.0,
        repetitions=10,
        diversity_prompt="List exactly three risks of autonomous agents, as a comma-separated line.",
        objective_prompt="Compute 10M tokens at $0.15/1M in cents. Answer as an integer.",
        expected_objective_answer="150",
    )
    assert summary_hot.unique_outputs > summary_det.unique_outputs


def test_tool_registry_validation_and_allowlist():
    registry = ToolRegistry()
    status, _, res = registry.validate_and_execute("unknown_tool", "{}")
    assert status == "rejected"
    assert "not in the allowlist" in res["error"]

    status, _, res = registry.validate_and_execute("fx", '{"amount": -5, "frm": "USD", "to": "INR"}')
    assert status == "validation_error"

    status, args, res = registry.validate_and_execute("fx", '{"amount": 250, "frm": "USD", "to": "INR"}')
    assert status == "success"
    assert args == {"amount": 250.0, "frm": "USD", "to": "INR"}
    assert res["result"] == 20800.0
    assert res["provider"] == "mock_offline_fx"


@pytest.mark.asyncio
async def test_parallel_tool_execution_and_tool_call_id_mapping():
    llm = LLMService(Settings(llm_mode="simulated"))
    svc = ToolService(llm)
    out = await svc.run_tool_loop(
        goal="Get the weather in Chennai and convert 250 USD into INR.",
        model="gpt-4o-mini",
        max_rounds=5,
    )
    assert out["parallel_batch_detected"] is True
    assert len(out["tool_calls"]) == 2
    call_ids = [tc.tool_call_id for tc in out["tool_calls"]]
    assert len(set(call_ids)) == 2
    tool_events = [e for e in out["structured_trace"]["events"] if e["type"] == "tool_result"]
    assert [e["tool_call_id"] for e in tool_events] == call_ids
    assert "20800.0" in out["final_answer"]


@pytest.mark.asyncio
async def test_cache_key_uniqueness_and_routing_policy():
    cache = CacheService(Settings(redis_url="redis://127.0.0.1:6399/15"))
    msgs = [{"role": "user", "content": "What is the capital of France?"}]
    k_mini = cache.build_exact_cache_key("gpt-4o-mini", msgs, {"temperature": 0.0})
    k_large = cache.build_exact_cache_key("gpt-4o", msgs, {"temperature": 0.0})
    k_temp = cache.build_exact_cache_key("gpt-4o-mini", msgs, {"temperature": 0.7})
    assert k_mini != k_large
    assert k_mini != k_temp

    await cache.set_exact(k_mini, {"content": "Paris"})
    assert await cache.get_exact(k_mini) == {"content": "Paris"}
    assert await cache.get_exact(k_large) is None
    assert cache.get_stats()["hits"] == 1
    assert cache.get_stats()["misses"] == 1

    router = RoutingService(RoutingPolicy(small_model="gpt-4o-mini", large_model="gpt-4o"))
    assert router.route(msgs).selected_model == "gpt-4o-mini"
    hard = [{"role": "user", "content": "Prove why this distributed lock fails under split brain."}]
    assert router.route(hard).selected_model == "gpt-4o"
