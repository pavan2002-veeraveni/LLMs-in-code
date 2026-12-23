"""Schemas for Agent Monitoring and Supervisor Status."""

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel


class AgentRunStatusItem(BaseModel):
    run_id: UUID
    experiment_id: UUID
    experiment_type: str
    experiment_name: str
    agent_name: str
    state: str
    started_at: datetime
    completed_at: Optional[datetime] = None
    duration_ms: float
    retry_count: int
    error_detail: Optional[str] = None


class AgentLogItem(BaseModel):
    id: UUID
    run_id: UUID
    agent_name: str
    event_type: str
    metadata: dict[str, Any]
    created_at: datetime


class AgentStatusListResponse(BaseModel):
    runs: list[AgentRunStatusItem]


class AgentLogsResponse(BaseModel):
    run_id: UUID
    logs: list[AgentLogItem]
