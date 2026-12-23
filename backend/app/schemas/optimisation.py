"""Schemas for Module 5: Cost Optimisation (Caching & Model Routing)."""

from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import ProviderMode


class OptimisationRunRequest(BaseModel):
    name: str = Field(default="100-Request Cache & Model Routing Benchmark")
    workload_size: int = Field(default=100, ge=10, le=500)
    small_model: str = Field(default="gpt-4o-mini")
    large_model: str = Field(default="gpt-4o")
    complexity_char_threshold: int = Field(default=280, ge=50, le=4000)
    hard_keywords: list[str] = Field(
        default_factory=lambda: ["prove", "plan", "refactor", "why", "architect", "derive"]
    )
    enable_exact_cache: bool = Field(default=True)
    enable_semantic_cache: bool = Field(default=True)
    semantic_similarity_threshold: float = Field(default=0.92, ge=0.5, le=0.999)


class WorkloadRequestOutcome(BaseModel):
    index: int
    category: str
    routed_model: str
    cache_status: str
    correct: bool
    baseline_cost_usd: float
    optimised_cost_usd: float


class OptimisationRunResponse(BaseModel):
    run_id: UUID
    experiment_id: UUID
    status: str
    provider_mode: ProviderMode
    workload_size: int
    hits: int
    misses: int
    hit_rate_pct: float
    api_requests_baseline: int
    api_requests_optimised: int
    baseline_cost_usd: float
    optimised_cost_usd: float
    savings_usd: float
    savings_pct: float
    baseline_accuracy: float
    optimised_accuracy: float
    accuracy_delta: float
    semantic_false_hits: int
    semantic_false_hit_rate_pct: Optional[float] = None
    sample_outcomes: list[WorkloadRequestOutcome]
