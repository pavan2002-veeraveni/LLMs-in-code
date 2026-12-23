"""Schemas for Module 3: Sampling Parameters & Determinism."""

from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import ProviderMode


class SamplingRunRequest(BaseModel):
    name: str = Field(default="Sampling & Determinism 6x20 Sweep")
    model: str = Field(default="gpt-4o-mini")
    temperatures: list[float] = Field(default_factory=lambda: [0.0, 0.7, 1.2])
    top_ps: list[float] = Field(default_factory=lambda: [1.0, 0.3])
    repetitions: int = Field(default=20, ge=1, le=50)
    diversity_prompt: str = Field(
        default="List exactly three risks of autonomous agents, as a comma-separated line."
    )
    objective_prompt: str = Field(
        default=(
            "Compute the exact result and reply with ONLY the integer: "
            "If an API charges $0.15 per 1M input tokens and $0.60 per 1M output tokens, "
            "how many cents does 10,000,000 input tokens cost? Answer as an integer."
        )
    )
    expected_objective_answer: str = Field(default="150")


class SamplingConfigSummary(BaseModel):
    temperature: float
    top_p: float
    total_runs: int
    unique_outputs: int
    unique_output_rate: float
    modal_share: float
    accuracy: float
    input_tokens: int
    output_tokens: int
    duration_ms: float
    sample_outputs: list[str]


class SamplingRunResponse(BaseModel):
    run_id: UUID
    experiment_id: UUID
    status: str
    provider_mode: ProviderMode
    total_executions: int
    results: list[SamplingConfigSummary]
    recommendation: str
