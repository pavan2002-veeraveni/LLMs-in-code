"""Schemas for Module 2: Context Window & Sliding-Window Summarisation."""

from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import ProviderMode


class ContextRunRequest(BaseModel):
    name: str = Field(default="Context Window 4x3 Grid & Sliding-Window Study")
    model: str = Field(default="gpt-4o-mini")
    sizes: list[int] = Field(default_factory=lambda: [2000, 8000, 32000, 100000])
    positions: list[float] = Field(default_factory=lambda: [0.05, 0.5, 0.95])
    needle: str = Field(default="The internal build code for release 7 is ORCHID-4417.")
    expected_answer: str = Field(default="ORCHID-4417")
    question: str = Field(default="What is the internal build code for release 7?")
    document_text: Optional[str] = Field(
        default=None,
        description="Optional uploaded or custom document filler text",
    )
    run_sliding_window: bool = Field(default=True)
    run_map_reduce: bool = Field(default=True)
    window_tokens: int = Field(default=4000, ge=500, le=32000)
    overlap_tokens: int = Field(default=400, ge=0, le=4000)
    model_context_limit: int = Field(default=24000, ge=2000, le=200000)


class ContextCellResult(BaseModel):
    document_tokens: int
    needle_position: float
    strategy: str
    retrieval_success: bool
    accuracy: float
    truncated: bool


class ContextRunResponse(BaseModel):
    run_id: UUID
    experiment_id: UUID
    status: str
    provider_mode: ProviderMode
    baseline_results: list[ContextCellResult]
    sliding_window_results: list[ContextCellResult]
    map_reduce_results: list[ContextCellResult]
    baseline_overall_accuracy: float
    sliding_window_accuracy_at_max: float
    map_reduce_accuracy_at_max: float
    lost_in_middle_analysis: str
