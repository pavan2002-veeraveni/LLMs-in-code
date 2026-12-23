"""Schemas for Dashboard and Reports."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class DashboardMetricsResponse(BaseModel):
    total_experiments: int
    completed_experiments: int
    failed_experiments: int
    running_experiments: int
    total_tokens: int
    total_api_spend_usd: float
    cache_hit_rate_pct: float
    cost_savings_usd: float
    avg_execution_duration_ms: float


class ReportItem(BaseModel):
    id: UUID
    experiment_id: UUID
    report_type: str
    file_path: str
    filename: str
    created_at: datetime


class ReportsListResponse(BaseModel):
    reports: list[ReportItem]
