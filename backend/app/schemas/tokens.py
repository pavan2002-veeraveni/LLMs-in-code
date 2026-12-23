"""Schemas for Module 1: Token Accounting."""

from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import ProviderMode


class TokenPromptItem(BaseModel):
    label: str = Field(..., min_length=1, max_length=128)
    system_prompt: str = Field(default="You are a concise engineering assistant.")
    user_prompt: str = Field(..., min_length=1, max_length=20_000)


class TokenEstimateRequest(BaseModel):
    model: str = Field(default="gpt-4o-mini")
    system_prompt: str = Field(default="You are a concise engineering assistant.")
    user_prompt: str = Field(..., min_length=1, max_length=20_000)
    max_output_tokens: int = Field(default=300, ge=1, le=16_384)


class TokenEstimateResponse(BaseModel):
    model: str
    encoding: str
    predicted_input_tokens: int
    max_output_tokens: int
    estimated_input_cost_usd: float
    estimated_max_output_cost_usd: float
    estimated_total_cost_usd: float


class TokenRunRequest(BaseModel):
    name: str = Field(default="Token Accounting 20-Prompt Benchmark")
    model: str = Field(default="gpt-4o-mini")
    max_output_tokens: int = Field(default=300, ge=1, le=4096)
    prompts: Optional[list[TokenPromptItem]] = None
    use_default_20_prompts: bool = Field(default=True)
    recompute_topic3_benchmark: bool = Field(default=True)


class TokenComparisonRow(BaseModel):
    prompt_label: str
    model_name: str
    predicted_tokens: int
    actual_tokens: int
    output_tokens: int
    error_pct: float
    actual_cost_usd: float


class Topic3RecomputedCost(BaseModel):
    total_calls: int
    total_input_tokens: int
    total_output_tokens: int
    recomputed_cost_usd: float
    note: str


class TokenRunResponse(BaseModel):
    run_id: UUID
    experiment_id: UUID
    status: str
    provider_mode: ProviderMode
    mean_error_pct: float
    within_2pct_target: bool
    total_actual_cost_usd: float
    rows: list[TokenComparisonRow]
    topic3_recomputed: Optional[Topic3RecomputedCost] = None
    discrepancy_explanation: str
