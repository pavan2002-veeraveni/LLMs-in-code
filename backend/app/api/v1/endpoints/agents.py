"""Agent monitor status, logs, and cancellation endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends

from app.api.deps import get_repository
from app.core.exceptions import NotFoundError
from app.core.security import AuthenticatedUser, require_permission
from app.repositories.experiment_repo import ExperimentRepository
from app.schemas.agents import (
    AgentLogItem,
    AgentLogsResponse,
    AgentRunStatusItem,
    AgentStatusListResponse,
)

router = APIRouter(prefix="/agents", tags=["Agent Monitor"])

AGENT_MAP = {
    "token_accounting": "TokenAgent",
    "context_window": "ContextAgent",
    "sampling_determinism": "SamplingAgent",
    "native_tool_calling": "ToolCallingAgent",
    "cost_optimisation": "OptimisationAgent",
}


@router.get("/status", response_model=AgentStatusListResponse)
async def get_agents_status(
    repo: ExperimentRepository = Depends(get_repository),
    _: AuthenticatedUser = Depends(require_permission("agents:monitor")),
) -> AgentStatusListResponse:
    rows = await repo.list_recent_runs(limit=50)
    items: list[AgentRunStatusItem] = []
    for run, exp in rows:
        logs = await repo.get_agent_logs(run.id)
        retry_count = sum(1 for log in logs if log.event_type == "agent_retry")
        errors = [
            str(log.event_metadata.get("error"))
            for log in logs
            if log.event_type in ("agent_failed", "run_failed") and log.event_metadata.get("error")
        ]
        duration_ms = (
            round(max(0.0, (run.completed_at - run.started_at).total_seconds() * 1000.0), 2)
            if run.completed_at and run.started_at
            else 0.0
        )
        items.append(
            AgentRunStatusItem(
                run_id=run.id,
                experiment_id=exp.id,
                experiment_type=exp.experiment_type,
                experiment_name=exp.name,
                agent_name=AGENT_MAP.get(exp.experiment_type, "SupervisorAgent"),
                state=run.status,
                started_at=run.started_at,
                completed_at=run.completed_at,
                duration_ms=duration_ms,
                retry_count=retry_count,
                error_detail=errors[-1] if errors else None,
            )
        )
    return AgentStatusListResponse(runs=items)


@router.get("/{run_id}/logs", response_model=AgentLogsResponse)
async def get_agent_run_logs(
    run_id: UUID,
    repo: ExperimentRepository = Depends(get_repository),
    _: AuthenticatedUser = Depends(require_permission("agents:monitor")),
) -> AgentLogsResponse:
    run = await repo.get_run(run_id)
    if not run:
        raise NotFoundError(f"Experiment run '{run_id}' not found")
    logs = await repo.get_agent_logs(run_id)
    return AgentLogsResponse(
        run_id=run_id,
        logs=[
            AgentLogItem(
                id=log.id,
                run_id=log.run_id,
                agent_name=log.agent_name,
                event_type=log.event_type,
                metadata=log.event_metadata,
                created_at=log.created_at,
            )
            for log in logs
        ],
    )


@router.post("/{run_id}/cancel")
async def cancel_run(
    run_id: UUID,
    repo: ExperimentRepository = Depends(get_repository),
    _: AuthenticatedUser = Depends(require_permission("agents:cancel")),
) -> dict:
    run = await repo.get_run(run_id)
    if not run:
        raise NotFoundError(f"Experiment run '{run_id}' not found")
    if run.status in {"completed", "failed", "cancelled"}:
        return {"run_id": str(run_id), "status": run.status, "cancelled": False}
    await repo.update_run_status(run_id, "cancelled")
    await repo.log_agent_event(run_id, "SupervisorAgent", "run_cancelled", {})
    return {"run_id": str(run_id), "status": "cancelled", "cancelled": True}
