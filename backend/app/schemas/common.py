"""Shared schema definitions."""

from datetime import datetime
from typing import Any, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, Field


ProviderMode = Literal["live", "simulated"]


class RunMetaResponse(BaseModel):
    run_id: UUID
    experiment_id: UUID
    status: str
    provider_mode: ProviderMode
    started_at: datetime
    completed_at: Optional[datetime] = None


class SettingsResponse(BaseModel):
    small_model: str
    large_model: str
    embedding_model: str
    llm_mode: str
    effective_provider_mode: ProviderMode
    has_live_api_key: bool
    masked_api_key: str
    max_upload_bytes: int
    max_run_budget_usd: float
    max_agent_rounds: int
    max_agent_retries: int
    rate_limit_requests_per_minute: int
    require_auth: bool


class AuthTokenRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=6, max_length=128)


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: UUID


class HealthResponse(BaseModel):
    status: str
    database: str
    redis: str
    provider_mode: ProviderMode
    details: dict[str, Any] = Field(default_factory=dict)
