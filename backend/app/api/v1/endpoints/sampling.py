"""Sampling and determinism endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends

from app.agents.sampling_agent import SamplingAgent
from app.agents.supervisor import SupervisorAgent
from app.api.deps import get_llm_service, get_report_service, get_repository
from app.core.exceptions import NotFoundError
from app.core.security import AuthenticatedUser, enforce_rate_limit, require_permission
from app.repositories.experiment_repo import ExperimentRepository
from app.schemas.sampling import SamplingConfigSummary, SamplingRunRequest, SamplingRunResponse
from app.services.llm_service import LLMService
from app.services.report_service import ReportService

router = APIRouter(prefix="/sampling", tags=["Sampling & Determinism"])


@router.post("/run", response_model=SamplingRunResponse, dependencies=[Depends(enforce_rate_limit)])
async def run_sampling_experiment(
    payload: SamplingRunRequest,
    repo: ExperimentRepository = Depends(get_repository),
    llm_service: LLMService = Depends(get_llm_service),
    report_service: ReportService = Depends(get_report_service),
    current_user: AuthenticatedUser = Depends(require_permission("experiments:run")),
) -> SamplingRunResponse:
    supervisor = SupervisorAgent(repo)
    agent = SamplingAgent(repo=repo, llm_service=llm_service, report_service=report_service)
    return await supervisor.dispatch(
        experiment_type="sampling_determinism",
        experiment_name=payload.name,
        configuration=payload.model_dump(mode="json"),
        agent=agent,
        payload=payload,
        user_id=current_user.id,
    )


@router.get("/results/{run_id}", response_model=SamplingRunResponse)
async def get_sampling_results(
    run_id: UUID,
    repo: ExperimentRepository = Depends(get_repository),
    llm_service: LLMService = Depends(get_llm_service),
    _: AuthenticatedUser = Depends(require_permission("experiments:read")),
) -> SamplingRunResponse:
    run = await repo.get_run(run_id)
    if not run:
        raise NotFoundError(f"Experiment run '{run_id}' not found")
    rows = await repo.get_sampling_results(run_id)
    if not rows:
        raise NotFoundError(f"No sampling results found for run '{run_id}'")

    summaries = [
        SamplingConfigSummary(
            temperature=r.temperature,
            top_p=r.top_p,
            total_runs=r.total_runs,
            unique_outputs=r.unique_outputs,
            unique_output_rate=round(r.unique_outputs / max(r.total_runs, 1), 4),
            modal_share=r.modal_share,
            accuracy=r.accuracy,
            input_tokens=r.input_tokens,
            output_tokens=r.output_tokens,
            duration_ms=r.duration_ms,
            sample_outputs=list(dict.fromkeys(r.outputs_payload.get("outputs", [])))[:5],
        )
        for r in rows
    ]
    return SamplingRunResponse(
        run_id=run.id,
        experiment_id=run.experiment_id,
        status=run.status,
        provider_mode=llm_service.provider_mode,  # type: ignore[arg-type]
        total_executions=sum(s.total_runs for s in summaries),
        results=summaries,
        recommendation="Use temperature=0.0, top_p=1.0 for agent decision loops and validate outputs.",
    )
