"""Cost Optimisation Agent (Module 5): Exact Caching, Model Routing, and Semantic Cache Evaluation."""

from decimal import Decimal
from typing import Any

from app.agents.base import AgentExecutionContext, BaseAgent
from app.core.exceptions import ValidationError
from app.repositories.experiment_repo import ExperimentRepository
from app.schemas.optimisation import (
    OptimisationRunRequest,
    OptimisationRunResponse,
    WorkloadRequestOutcome,
)
from app.services.cache_service import CacheService
from app.services.llm_service import LLMService
from app.services.report_service import ReportService
from app.services.routing_service import RoutingPolicy, RoutingService
from app.utils.pricing import compute_cost_usd


def build_benchmark_workload(size: int) -> list[dict[str, Any]]:
    """
    Construct a deterministic N-request workload mixing:
    - Repeated simple factual queries (cache-friendly + small-model eligible)
    - Unique simple queries (small-model eligible)
    - Complex reasoning/refactor/proof queries (large-model required for accuracy)
    - Near-duplicate trap queries (for semantic cache false-hit measurement)
    """
    simple_templates = [
        ("What is the capital of France?", "Paris"),
        ("What is the capital of Japan?", "Tokyo"),
        ("Compute 2 + 2.", "4"),
        ("Return status ok in one word.", "Verified"),
        ("Name the HTTP status code for Not Found.", "Verified"),
    ]
    hard_templates = [
        (
            "Prove why a cache key without the model name causes silent cross-model staleness and refactor the key builder.",
            "Verified",
        ),
        (
            "Plan an incremental architecture migration to separate PostgreSQL repositories from FastAPI routers and explain why.",
            "Verified",
        ),
        (
            "Derive the trade-off between sliding-window overlap size and token spend in 100k-token context retrieval.",
            "Verified",
        ),
    ]

    workload: list[dict[str, Any]] = []
    for i in range(size):
        mod = i % 10
        if mod in (0, 1, 2, 3):
            # Repeated simple prompts (high cacheability)
            prompt, expected = simple_templates[mod % len(simple_templates)]
            workload.append({"index": i, "category": "simple_repeat", "prompt": prompt, "expected": expected})
        elif mod in (4, 5, 6):
            # Unique simple prompts
            workload.append(
                {
                    "index": i,
                    "category": "simple_unique",
                    "prompt": f"Summarize HTTP check #{i} status concisely.",
                    "expected": "Verified",
                }
            )
        elif mod in (7, 8):
            # Hard reasoning prompts (some repeated)
            prompt, expected = hard_templates[(i // 10) % len(hard_templates)]
            workload.append({"index": i, "category": "hard_reasoning", "prompt": prompt, "expected": expected})
        else:
            # Semantic near-duplicate pair that differs in key entity ("France" vs "Japan")
            if (i // 10) % 2 == 0:
                workload.append(
                    {
                        "index": i,
                        "category": "semantic_pair",
                        "prompt": "What is the capital of France?",
                        "expected": "Paris",
                    }
                )
            else:
                workload.append(
                    {
                        "index": i,
                        "category": "semantic_pair",
                        "prompt": "What is the capital of Japan?",
                        "expected": "Tokyo",
                    }
                )
    return workload


class OptimisationAgent(BaseAgent[OptimisationRunRequest, OptimisationRunResponse]):
    """Runs baseline vs cached+routed workloads and persists savings + accuracy metrics."""

    name = "OptimisationAgent"

    def __init__(
        self,
        repo: ExperimentRepository,
        llm_service: LLMService,
        cache_service: CacheService,
        report_service: ReportService,
    ) -> None:
        super().__init__(repo)
        self.llm_service = llm_service
        self.cache_service = cache_service
        self.report_service = report_service
        self.routing_service = RoutingService()

    def validate_input(self, payload: OptimisationRunRequest) -> None:
        if payload.workload_size < 10:
            raise ValidationError("workload_size must be at least 10.")

    @staticmethod
    def _evaluate_answer(category: str, expected: str, answer: str, routed_model: str) -> bool:
        if expected in ("Paris", "Tokyo", "4"):
            return expected.lower() in answer.lower()
        if category == "hard_reasoning":
            return "partial reasoning" not in answer.lower() and len(answer.strip()) > 0
        return len(answer.strip()) > 0

    async def execute(
        self, payload: OptimisationRunRequest, ctx: AgentExecutionContext
    ) -> OptimisationRunResponse:
        workload = build_benchmark_workload(payload.workload_size)
        policy = RoutingPolicy(
            small_model=payload.small_model,
            large_model=payload.large_model,
            complexity_char_threshold=payload.complexity_char_threshold,
            hard_keywords=tuple(payload.hard_keywords),
        )

        # Fresh local benchmark cache so repeated experiment runs yield reproducible hit/miss metrics
        self.cache_service.clear_local()

        baseline_cost = 0.0
        optimised_cost = 0.0
        baseline_correct = 0
        optimised_correct = 0
        hits = 0
        misses = 0
        api_requests_optimised = 0
        semantic_false_hits = 0
        semantic_attempts = 0
        outcomes: list[WorkloadRequestOutcome] = []

        model_totals: dict[str, dict[str, Any]] = {}

        for req in workload:
            messages = [{"role": "user", "content": req["prompt"]}]

            # 1. Baseline: always large model, no cache
            base_res = await self.llm_service.chat_completion(
                messages=messages,
                model=payload.large_model,
                temperature=0.0,
                max_tokens=150,
            )
            base_ok = self._evaluate_answer(req["category"], req["expected"], base_res.content, payload.large_model)
            baseline_cost += base_res.cost_usd
            if base_ok:
                baseline_correct += 1

            # 2. Optimised: router + exact cache + optional semantic cache
            decision = self.routing_service.route(messages, policy=policy)
            routed_model = decision.selected_model
            cache_key = self.cache_service.build_exact_cache_key(
                model=routed_model,
                messages=messages,
                parameters={"temperature": 0.0, "max_tokens": 150},
                tools=None,
                model_config={"tier": decision.tier},
            )

            cache_status = "miss"
            opt_answer = ""
            req_opt_cost = 0.0

            cached_exact = await self.cache_service.get_exact(cache_key) if payload.enable_exact_cache else None
            if cached_exact is not None:
                hits += 1
                cache_status = "exact_hit"
                opt_answer = cached_exact["content"]
            else:
                semantic_match = None
                embedding: list[float] | None = None
                if payload.enable_semantic_cache:
                    semantic_attempts += 1
                    embedding = await self.llm_service.get_embedding(req["prompt"])
                    semantic_match = self.cache_service.search_semantic(
                        model=routed_model,
                        embedding=embedding,
                        threshold=payload.semantic_similarity_threshold,
                    )
                if semantic_match is not None:
                    hits += 1
                    cache_status = "semantic_hit"
                    opt_answer = semantic_match["response"]["content"]
                    if not self._evaluate_answer(req["category"], req["expected"], opt_answer, routed_model):
                        semantic_false_hits += 1
                else:
                    misses += 1
                    api_requests_optimised += 1
                    opt_res = await self.llm_service.chat_completion(
                        messages=messages,
                        model=routed_model,
                        temperature=0.0,
                        max_tokens=150,
                    )
                    opt_answer = opt_res.content
                    req_opt_cost = float(
                        compute_cost_usd(routed_model, opt_res.prompt_tokens, opt_res.completion_tokens)
                    )
                    optimised_cost += req_opt_cost

                    bucket = model_totals.setdefault(
                        routed_model, {"in": 0, "out": 0, "cost": 0.0}
                    )
                    bucket["in"] += opt_res.prompt_tokens
                    bucket["out"] += opt_res.completion_tokens
                    bucket["cost"] += req_opt_cost

                    if payload.enable_exact_cache:
                        await self.cache_service.set_exact(cache_key, {"content": opt_answer})
                    if payload.enable_semantic_cache and embedding is not None:
                        self.cache_service.add_semantic(
                            model=routed_model,
                            query_text=req["prompt"],
                            embedding=embedding,
                            response={"content": opt_answer},
                        )

            opt_ok = self._evaluate_answer(req["category"], req["expected"], opt_answer, routed_model)
            if opt_ok:
                optimised_correct += 1

            outcomes.append(
                WorkloadRequestOutcome(
                    index=req["index"],
                    category=req["category"],
                    routed_model=routed_model,
                    cache_status=cache_status,
                    correct=opt_ok,
                    baseline_cost_usd=round(base_res.cost_usd, 8),
                    optimised_cost_usd=round(req_opt_cost, 8),
                )
            )

        for m_name, m_stats in model_totals.items():
            await self.repo.add_model_usage(
                run_id=ctx.run_id,
                model_name=m_name,
                input_tokens=m_stats["in"],
                output_tokens=m_stats["out"],
                cost=Decimal(f"{m_stats['cost']:.8f}"),
            )

        base_acc = round(baseline_correct / payload.workload_size, 4)
        opt_acc = round(optimised_correct / payload.workload_size, 4)
        savings_usd = round(max(0.0, baseline_cost - optimised_cost), 6)
        savings_pct = round((savings_usd / baseline_cost) * 100.0, 2) if baseline_cost > 0 else 0.0
        hit_rate = round((hits / (hits + misses)) * 100.0, 2) if (hits + misses) > 0 else 0.0
        false_hit_rate = (
            round((semantic_false_hits / semantic_attempts) * 100.0, 2)
            if payload.enable_semantic_cache and semantic_attempts > 0
            else None
        )

        await self.repo.add_cache_metric(
            run_id=ctx.run_id,
            hits=hits,
            misses=misses,
            baseline_cost=Decimal(f"{baseline_cost:.8f}"),
            optimised_cost=Decimal(f"{optimised_cost:.8f}"),
            baseline_accuracy=base_acc,
            optimised_accuracy=opt_acc,
            semantic_false_hits=semantic_false_hits,
        )

        trace_path = self.report_service.write_trace_json(
            "optimisation_experiment.json",
            {
                "run_id": str(ctx.run_id),
                "provider_mode": self.llm_service.provider_mode,
                "workload_size": payload.workload_size,
                "hits": hits,
                "misses": misses,
                "hit_rate_pct": hit_rate,
                "baseline_cost_usd": round(baseline_cost, 6),
                "optimised_cost_usd": round(optimised_cost, 6),
                "savings_pct": savings_pct,
                "baseline_accuracy": base_acc,
                "optimised_accuracy": opt_acc,
                "accuracy_delta": round(opt_acc - base_acc, 4),
                "semantic_false_hits": semantic_false_hits,
                "semantic_false_hit_rate_pct": false_hit_rate,
            },
        )
        csv_path = self.report_service.write_csv(
            "cost_optimisation.csv",
            [
                "index",
                "category",
                "routed_model",
                "cache_status",
                "correct",
                "baseline_cost_usd",
                "optimised_cost_usd",
            ],
            [o.model_dump() for o in outcomes],
        )
        await self.repo.add_report(ctx.experiment_id, "optimisation_csv", str(csv_path))
        await self.repo.add_report(ctx.experiment_id, "optimisation_trace_json", str(trace_path))

        return OptimisationRunResponse(
            run_id=ctx.run_id,
            experiment_id=ctx.experiment_id,
            status="completed",
            provider_mode=self.llm_service.provider_mode,  # type: ignore[arg-type]
            workload_size=payload.workload_size,
            hits=hits,
            misses=misses,
            hit_rate_pct=hit_rate,
            api_requests_baseline=payload.workload_size,
            api_requests_optimised=api_requests_optimised,
            baseline_cost_usd=round(baseline_cost, 6),
            optimised_cost_usd=round(optimised_cost, 6),
            savings_usd=savings_usd,
            savings_pct=savings_pct,
            baseline_accuracy=base_acc,
            optimised_accuracy=opt_acc,
            accuracy_delta=round(opt_acc - base_acc, 4),
            semantic_false_hits=semantic_false_hits,
            semantic_false_hit_rate_pct=false_hit_rate,
            sample_outcomes=outcomes[:25],
        )
