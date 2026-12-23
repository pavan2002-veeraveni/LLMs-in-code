"""Schemas for Module 4: Native Function Calling."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import ProviderMode


class ToolRunRequest(BaseModel):
    name: str = Field(default="Native Parallel Function Calling")
    model: str = Field(default="gpt-4o-mini")
    goal: str = Field(
        default="Get the weather in Chennai and convert 250 USD into INR."
    )
    max_rounds: int = Field(default=5, ge=1, le=10)


class ToolTraceItem(BaseModel):
    round_index: int
    tool_call_id: str
    tool_name: str
    arguments: dict[str, Any]
    status: str
    result: dict[str, Any]
    duration_ms: float
    executed_at: datetime


class ToolComparisonMetric(BaseModel):
    dimension: str
    native_function_calling: str
    hand_parsed_json: str


class ToolRunResponse(BaseModel):
    run_id: UUID
    experiment_id: UUID
    status: str
    provider_mode: ProviderMode
    goal: str
    final_answer: str
    rounds_used: int
    parallel_batch_detected: bool
    tool_calls: list[ToolTraceItem]
    structured_trace: dict[str, Any]
    comparison: list[ToolComparisonMetric]
