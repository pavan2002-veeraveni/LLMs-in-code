"""Cost optimisation (caching and routing) endpoints."""

from uuid import UUID

from fastapi import APIRouter, Depends

from app.agents.optimisation_agent import OptimisationAgent
from app.agents.supervisor import SupervisorAgent
from app.api.deps import (
    get_cache_service,
    get_llm_service,
    get_report_service,
    get_repository,
)
from app.core.exceptions import NotFoundError
from app.core.security import AuthenticatedUser, enforce_rate_limit, require_permission
from app.repositories.experiment_repo import ExperimentRepository
from app.schemas.optimisation import OptimisationRunRequest, OptimisationRunResponse
from app.services.cache_service import CacheService
from app.services.llm_service import LLMService
from app.services.report_service import ReportService

router = APIRouter(prefix="/optimisation", tags=["Cost Optimisation"])


@router.post("/run", response_model=OptimisationRunResponse, dependencies=[Depends(enforce_rate_limit)])
async def run_optimisation_experiment(
    payload: OptimisationRunRequest,
    repo: ExperimentRepository = Depends(get_repository),
    llm_service: LLMService = Depends(get_llm_service),
    cache_service: CacheService = Depends(get_cache_service),
    report_service: ReportService = Depends(get_report_service),
    current_user: AuthenticatedUser = Depends(require_permission("experiments:run")),
) -> OptimisationRunResponse:
    supervisor = SupervisorAgent(repo)
    agent = OptimisationAgent(
        repo=repo,
        llm_service=llm_service,
        cache_service=cache_service,
        report_service=report_service,
    )
    return await supervisor.dispatch(
        experiment_type="cost_optimisation",
        experiment_name=payload.name,
        configuration=payload.model_dump(mode="json"),
        agent=agent,
        payload=payload,
        user_id=current_user.id,
    )


@router.get("/results/{run_id}", response_model=OptimisationRunResponse)
async def get_optimisation_results(
    run_id: UUID,
    repo: ExperimentRepository = Depends(get_repository),
    llm_service: LLMService = Depends(get_llm_service),
    _: AuthenticatedUser = Depends(require_permission("experiments:read")),
) -> OptimisationRunResponse:
    run = await repo.get_run(run_id)
    if not run:
        raise NotFoundError(f"Experiment run '{run_id}' not found")
    metrics = await repo.get_cache_metrics(run_id)
    if not metrics:
        raise NotFoundError(f"No cache metrics found for run '{run_id}'")

    m = metrics[0]
    total = m.hits + m.misses
    base_cost = float(m.baseline_cost)
    opt_cost = float(m.optimised_cost)
    savings = round(max(0.0, base_cost - opt_cost), 6)
    savings_pct = round((savings / base_cost) * 100.0, 2) if base_cost > 0 else 0.0
    hit_rate = round((m.hits / total) * 100.0, 2) if total > 0 else 0.0
    return OptimisationRunResponse(
        run_id=run.id,
        experiment_id=run.experiment_id,
        status=run.status,
        provider_mode=llm_service.provider_mode,  # type: ignore[arg-type]
        workload_size=total,
        hits=m.hits,
        misses=m.misses,
        hit_rate_pct=hit_rate,
        api_requests_baseline=total,
        api_requests_optimised=m.misses,
        baseline_cost_usd=base_cost,
        optimised_cost_usd=opt_cost,
        savings_usd=savings,
        savings_pct=savings_pct,
        baseline_accuracy=m.baseline_accuracy,
        optimised_accuracy=m.optimised_accuracy,
        accuracy_delta=round(m.optimised_accuracy - m.baseline_accuracy, 4),
        semantic_false_hits=m.semantic_false_hits,
        semantic_false_hit_rate_pct=None,
        sample_outcomes=[],
    )
