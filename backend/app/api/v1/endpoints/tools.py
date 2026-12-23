"""Native function calling endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends

from app.agents.supervisor import SupervisorAgent
from app.agents.tool_calling_agent import ToolCallingAgent
from app.api.deps import get_llm_service, get_report_service, get_repository
from app.core.exceptions import NotFoundError
from app.core.security import AuthenticatedUser, enforce_rate_limit, require_permission
from app.repositories.experiment_repo import ExperimentRepository
from app.schemas.tools import ToolRunRequest, ToolRunResponse, ToolTraceItem
from app.services.llm_service import LLMService
from app.services.report_service import ReportService
from app.services.tool_service import TOOL_SPECS, ToolService

router = APIRouter(prefix="/tools", tags=["Native Tool Calling"])


@router.get("/registry")
async def list_registered_tools(
    _: AuthenticatedUser = Depends(require_permission("experiments:read")),
) -> dict:
    return {"tools": TOOL_SPECS}


@router.post("/run", response_model=ToolRunResponse, dependencies=[Depends(enforce_rate_limit)])
async def run_tool_calling_experiment(
    payload: ToolRunRequest,
    repo: ExperimentRepository = Depends(get_repository),
    llm_service: LLMService = Depends(get_llm_service),
    report_service: ReportService = Depends(get_report_service),
    current_user: AuthenticatedUser = Depends(require_permission("experiments:run")),
) -> ToolRunResponse:
    supervisor = SupervisorAgent(repo)
    agent = ToolCallingAgent(repo=repo, llm_service=llm_service, report_service=report_service)
    return await supervisor.dispatch(
        experiment_type="native_tool_calling",
        experiment_name=payload.name,
        configuration=payload.model_dump(mode="json"),
        agent=agent,
        payload=payload,
        user_id=current_user.id,
    )


@router.get("/traces/{run_id}", response_model=ToolRunResponse)
async def get_tool_traces(
    run_id: UUID,
    repo: ExperimentRepository = Depends(get_repository),
    llm_service: LLMService = Depends(get_llm_service),
    _: AuthenticatedUser = Depends(require_permission("experiments:read")),
) -> ToolRunResponse:
    run = await repo.get_run(run_id)
    if not run:
        raise NotFoundError(f"Experiment run '{run_id}' not found")
    pairs = await repo.get_tool_calls_with_traces(run_id)
    items: list[ToolTraceItem] = []
    for call, traces in pairs:
        trace = traces[0] if traces else None
        items.append(
            ToolTraceItem(
                round_index=call.round_index,
                tool_call_id=call.tool_call_id,
                tool_name=call.tool_name,
                arguments=call.arguments,
                status=call.status,
                result=trace.result if trace else {},
                duration_ms=trace.duration_ms if trace else 0.0,
                executed_at=trace.executed_at if trace else run.started_at,
            )
        )
    rounds_used = max((i.round_index for i in items), default=0) + 1
    parallel_detected = len([i for i in items if i.round_index == 1]) > 1
    return ToolRunResponse(
        run_id=run.id,
        experiment_id=run.experiment_id,
        status=run.status,
        provider_mode=llm_service.provider_mode,  # type: ignore[arg-type]
        goal=str(run.configuration.get("goal", "")),
        final_answer="Persisted trace loaded from database.",
        rounds_used=rounds_used,
        parallel_batch_detected=parallel_detected,
        tool_calls=items,
        structured_trace={"run_id": str(run.id), "tool_calls": [i.model_dump(mode="json") for i in items]},
        comparison=ToolService.native_vs_hand_parsed_comparison(),
    )
