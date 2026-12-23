"""Token accounting endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends

from app.agents.supervisor import SupervisorAgent
from app.agents.token_agent import TokenAgent
from app.api.deps import (
    get_llm_service,
    get_report_service,
    get_repository,
)
from app.core.exceptions import NotFoundError
from app.core.security import AuthenticatedUser, enforce_rate_limit, require_permission
from app.repositories.experiment_repo import ExperimentRepository
from app.schemas.tokens import (
    TokenComparisonRow,
    TokenEstimateRequest,
    TokenEstimateResponse,
    TokenRunRequest,
    TokenRunResponse,
)
from app.services.llm_service import LLMService
from app.services.report_service import ReportService
from app.services.token_service import TokenService

router = APIRouter(prefix="/tokens", tags=["Token Accounting"])


@router.post("/estimate", response_model=TokenEstimateResponse)
async def estimate_tokens(
    payload: TokenEstimateRequest,
    llm_service: LLMService = Depends(get_llm_service),
    _: AuthenticatedUser = Depends(require_permission("experiments:read")),
) -> TokenEstimateResponse:
    service = TokenService(llm_service)
    return service.estimate(
        model=payload.model,
        system_prompt=payload.system_prompt,
        user_prompt=payload.user_prompt,
        max_output_tokens=payload.max_output_tokens,
    )


@router.post("/run", response_model=TokenRunResponse, dependencies=[Depends(enforce_rate_limit)])
async def run_token_experiment(
    payload: TokenRunRequest,
    repo: ExperimentRepository = Depends(get_repository),
    llm_service: LLMService = Depends(get_llm_service),
    report_service: ReportService = Depends(get_report_service),
    current_user: AuthenticatedUser = Depends(require_permission("experiments:run")),
) -> TokenRunResponse:
    supervisor = SupervisorAgent(repo)
    agent = TokenAgent(repo=repo, llm_service=llm_service, report_service=report_service)
    return await supervisor.dispatch(
        experiment_type="token_accounting",
        experiment_name=payload.name,
        configuration=payload.model_dump(mode="json"),
        agent=agent,
        payload=payload,
        user_id=current_user.id,
    )


@router.get("/results/{run_id}", response_model=TokenRunResponse)
async def get_token_results(
    run_id: UUID,
    repo: ExperimentRepository = Depends(get_repository),
    llm_service: LLMService = Depends(get_llm_service),
    _: AuthenticatedUser = Depends(require_permission("experiments:read")),
) -> TokenRunResponse:
    run = await repo.get_run(run_id)
    if not run:
        raise NotFoundError(f"Experiment run '{run_id}' not found")
    usages = await repo.get_token_usages(run_id)
    if not usages:
        raise NotFoundError(f"No token accounting results found for run '{run_id}'")

    rows = [
        TokenComparisonRow(
            prompt_label=u.prompt_label,
            model_name=u.model_name,
            predicted_tokens=u.predicted_tokens,
            actual_tokens=u.actual_tokens,
            output_tokens=u.output_tokens,
            error_pct=u.error_pct,
            actual_cost_usd=float(u.actual_cost),
        )
        for u in usages
    ]
    mean_err = round(sum(r.error_pct for r in rows) / len(rows), 2)
    total_cost = round(sum(r.actual_cost_usd for r in rows), 6)
    return TokenRunResponse(
        run_id=run.id,
        experiment_id=run.experiment_id,
        status=run.status,
        provider_mode=llm_service.provider_mode,  # type: ignore[arg-type]
        mean_error_pct=mean_err,
        within_2pct_target=mean_err <= 2.0,
        total_actual_cost_usd=total_cost,
        rows=rows,
        topic3_recomputed=None,
        discrepancy_explanation=(
            "Predicted counts include per-message framing overhead and reply priming tokens."
        ),
    )
