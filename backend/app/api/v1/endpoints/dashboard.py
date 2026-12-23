"""Dashboard metrics endpoints."""

from fastapi import APIRouter, Depends

from app.api.deps import get_repository
from app.core.security import AuthenticatedUser, require_permission
from app.repositories.experiment_repo import ExperimentRepository
from app.schemas.dashboard import DashboardMetricsResponse

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/metrics", response_model=DashboardMetricsResponse)
async def get_dashboard_metrics(
    repo: ExperimentRepository = Depends(get_repository),
    _: AuthenticatedUser = Depends(require_permission("dashboard:read")),
) -> DashboardMetricsResponse:
    aggregates = await repo.get_dashboard_aggregates()
    return DashboardMetricsResponse(**aggregates)
