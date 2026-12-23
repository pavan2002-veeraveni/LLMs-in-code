"""Context window and sliding-window summarisation endpoints."""

import json
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, UploadFile

from app.agents.context_agent import ContextAgent
from app.agents.supervisor import SupervisorAgent
from app.api.deps import get_app_settings, get_llm_service, get_report_service, get_repository
from app.core.config import Settings
from app.core.exceptions import NotFoundError, ValidationError
from app.core.security import AuthenticatedUser, enforce_rate_limit, read_validated_upload, require_permission
from app.repositories.experiment_repo import ExperimentRepository
from app.schemas.context import ContextCellResult, ContextRunRequest, ContextRunResponse
from app.services.llm_service import LLMService
from app.services.report_service import ReportService

router = APIRouter(prefix="/context", tags=["Context Window"])


@router.post("/run", response_model=ContextRunResponse, dependencies=[Depends(enforce_rate_limit)])
async def run_context_experiment(
    payload: ContextRunRequest,
    repo: ExperimentRepository = Depends(get_repository),
    llm_service: LLMService = Depends(get_llm_service),
    report_service: ReportService = Depends(get_report_service),
    current_user: AuthenticatedUser = Depends(require_permission("experiments:run")),
) -> ContextRunResponse:
    supervisor = SupervisorAgent(repo)
    agent = ContextAgent(repo=repo, llm_service=llm_service, report_service=report_service)
    return await supervisor.dispatch(
        experiment_type="context_window",
        experiment_name=payload.name,
        configuration=payload.model_dump(mode="json", exclude={"document_text"}),
        agent=agent,
        payload=payload,
        user_id=current_user.id,
    )


@router.post(
    "/upload",
    response_model=ContextRunResponse,
    dependencies=[Depends(enforce_rate_limit)],
)
async def upload_document_and_run(
    file: UploadFile = File(...),
    model: str = Form("gpt-4o-mini"),
    sizes_json: str = Form("[2000, 8000, 32000, 100000]"),
    positions_json: str = Form("[0.05, 0.5, 0.95]"),
    settings: Settings = Depends(get_app_settings),
    repo: ExperimentRepository = Depends(get_repository),
    llm_service: LLMService = Depends(get_llm_service),
    report_service: ReportService = Depends(get_report_service),
    current_user: AuthenticatedUser = Depends(require_permission("experiments:run")),
) -> ContextRunResponse:
    document_text = await read_validated_upload(file, settings)
    try:
        sizes = json.loads(sizes_json)
        positions = json.loads(positions_json)
        if not isinstance(sizes, list) or not all(isinstance(s, int) and s > 0 for s in sizes):
            raise ValueError("sizes_json must be a JSON array of positive integers.")
        if not isinstance(positions, list) or not all(
            isinstance(p, (int, float)) and 0.0 <= float(p) <= 1.0 for p in positions
        ):
            raise ValueError("positions_json must be a JSON array of floats between 0.0 and 1.0.")
    except (json.JSONDecodeError, ValueError) as exc:
        raise ValidationError(f"Invalid context grid parameters: {exc}") from exc

    payload = ContextRunRequest(
        name=f"Context Experiment ({file.filename})",
        model=model,
        sizes=sizes,
        positions=[float(p) for p in positions],
        document_text=document_text,
    )
    supervisor = SupervisorAgent(repo)
    agent = ContextAgent(repo=repo, llm_service=llm_service, report_service=report_service)
    return await supervisor.dispatch(
        experiment_type="context_window",
        experiment_name=payload.name,
        configuration=payload.model_dump(mode="json", exclude={"document_text"}),
        agent=agent,
        payload=payload,
        user_id=current_user.id,
    )


@router.get("/results/{run_id}", response_model=ContextRunResponse)
async def get_context_results(
    run_id: UUID,
    repo: ExperimentRepository = Depends(get_repository),
    llm_service: LLMService = Depends(get_llm_service),
    _: AuthenticatedUser = Depends(require_permission("experiments:read")),
) -> ContextRunResponse:
    run = await repo.get_run(run_id)
    if not run:
        raise NotFoundError(f"Experiment run '{run_id}' not found")
    rows = await repo.get_context_results(run_id)
    if not rows:
        raise NotFoundError(f"No context results found for run '{run_id}'")

    cells = [
        ContextCellResult(
            document_tokens=r.document_tokens,
            needle_position=r.needle_position,
            strategy=r.strategy,
            retrieval_success=r.retrieval_success,
            accuracy=r.accuracy,
            truncated=r.truncated,
        )
        for r in rows
    ]
    baseline = [c for c in cells if c.strategy == "baseline"]
    sliding = [c for c in cells if c.strategy == "sliding_window"]
    map_reduce = [c for c in cells if c.strategy == "map_reduce"]
    max_tokens = max((c.document_tokens for c in cells), default=0)

    def _acc(group: list[ContextCellResult]) -> float:
        return round(sum(c.accuracy for c in group) / len(group), 4) if group else 0.0

    sw_max = [c for c in sliding if c.document_tokens == max_tokens]
    mr_max = [c for c in map_reduce if c.document_tokens == max_tokens]
    return ContextRunResponse(
        run_id=run.id,
        experiment_id=run.experiment_id,
        status=run.status,
        provider_mode=llm_service.provider_mode,  # type: ignore[arg-type]
        baseline_results=baseline,
        sliding_window_results=sliding,
        map_reduce_results=map_reduce,
        baseline_overall_accuracy=_acc(baseline),
        sliding_window_accuracy_at_max=_acc(sw_max),
        map_reduce_accuracy_at_max=_acc(mr_max),
        lost_in_middle_analysis="Loaded persisted context grid results.",
    )
