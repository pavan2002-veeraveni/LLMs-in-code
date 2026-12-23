"""
Topic 6 — Task 5: Cost Control through Exact-Match Caching, Model Routing, and Semantic Cache Evaluation.
"""

import asyncio
from typing import Any

from app.agents.optimisation_agent import build_benchmark_workload
from app.core.config import get_settings
from app.services.cache_service import CacheService
from app.services.llm_service import LLMService
from app.services.report_service import ReportService
from app.services.routing_service import RoutingPolicy, RoutingService
from app.utils.pricing import compute_cost_usd


async def run_cost_benchmark(workload_size: int = 100) -> dict[str, Any]:
    settings = get_settings()
    llm = LLMService(settings)
    cache = CacheService(settings)
    cache.clear_local()
    router = RoutingService(
        RoutingPolicy(small_model=settings.small_model, large_model=settings.large_model)
    )
    reporter = ReportService(settings)
    workload = build_benchmark_workload(workload_size)

    baseline_cost = 0.0
    optimised_cost = 0.0
    baseline_correct = 0
    optimised_correct = 0
    hits = 0
    misses = 0
    semantic_false_hits = 0
    semantic_attempts = 0
    rows: list[dict[str, Any]] = []

    for req in workload:
        msgs = [{"role": "user", "content": req["prompt"]}]
        b_res = await llm.chat_completion(msgs, model=settings.large_model, temperature=0.0, max_tokens=150)
        baseline_cost += b_res.cost_usd
        if req["expected"].lower() in b_res.content.lower() or "partial reasoning" not in b_res.content.lower():
            baseline_correct += 1

        decision = router.route(msgs)
        key = cache.build_exact_cache_key(
            model=decision.selected_model,
            messages=msgs,
            parameters={"temperature": 0.0, "max_tokens": 150},
            model_config={"tier": decision.tier},
        )
        cached = await cache.get_exact(key)
        req_opt_cost = 0.0
        cache_status = "miss"
        if cached is not None:
            hits += 1
            cache_status = "exact_hit"
            answer = cached["content"]
        else:
            semantic_attempts += 1
            emb = await llm.get_embedding(req["prompt"])
            sem = cache.search_semantic(decision.selected_model, emb, threshold=0.92)
            if sem is not None:
                hits += 1
                cache_status = "semantic_hit"
                answer = sem["response"]["content"]
                if req["expected"] in ("Paris", "Tokyo", "4") and req["expected"].lower() not in answer.lower():
                    semantic_false_hits += 1
            else:
                misses += 1
                o_res = await llm.chat_completion(msgs, model=decision.selected_model, temperature=0.0, max_tokens=150)
                answer = o_res.content
                req_opt_cost = float(compute_cost_usd(decision.selected_model, o_res.prompt_tokens, o_res.completion_tokens))
                optimised_cost += req_opt_cost
                await cache.set_exact(key, {"content": answer})
                cache.add_semantic(decision.selected_model, req["prompt"], emb, {"content": answer})

        ok = (
            req["expected"].lower() in answer.lower()
            if req["expected"] in ("Paris", "Tokyo", "4")
            else ("partial reasoning" not in answer.lower() and len(answer.strip()) > 0)
        )
        if ok:
            optimised_correct += 1

        rows.append(
            {
                "index": req["index"],
                "category": req["category"],
                "routed_model": decision.selected_model,
                "cache_status": cache_status,
                "correct": ok,
                "baseline_cost_usd": round(b_res.cost_usd, 8),
                "optimised_cost_usd": round(req_opt_cost, 8),
            }
        )

    hit_rate = round((hits / (hits + misses)) * 100.0, 2)
    savings_pct = round(((baseline_cost - optimised_cost) / max(baseline_cost, 1e-9)) * 100.0, 2)
    summary = {
        "provider_mode": llm.provider_mode,
        "workload_size": workload_size,
        "hits": hits,
        "misses": misses,
        "hit_rate_pct": hit_rate,
        "baseline_cost_usd": round(baseline_cost, 6),
        "optimised_cost_usd": round(optimised_cost, 6),
        "savings_pct": savings_pct,
        "baseline_accuracy": round(baseline_correct / workload_size, 4),
        "optimised_accuracy": round(optimised_correct / workload_size, 4),
        "semantic_false_hits": semantic_false_hits,
        "semantic_false_hit_rate_pct": round((semantic_false_hits / max(semantic_attempts, 1)) * 100.0, 2),
    }
    reporter.write_trace_json("optimisation_experiment.json", summary)
    reporter.write_csv(
        "cost_optimisation.csv",
        ["index", "category", "routed_model", "cache_status", "correct", "baseline_cost_usd", "optimised_cost_usd"],
        rows,
    )
    return summary


if __name__ == "__main__":
    out = asyncio.run(run_cost_benchmark())
    print(out)
