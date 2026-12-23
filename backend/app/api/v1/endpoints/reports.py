"""Reports listing, metadata retrieval, and file download endpoints."""

from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse

from app.api.deps import get_app_settings, get_repository
from app.core.config import Settings
from app.core.exceptions import NotFoundError, PlatformError
from app.core.security import AuthenticatedUser, require_permission
from app.repositories.experiment_repo import ExperimentRepository
from app.schemas.dashboard import ReportItem, ReportsListResponse

router = APIRouter(prefix="/reports", tags=["Reports"])


def _resolve_safe_artifact_path(raw_path: str, settings: Settings) -> Path:
    """Ensure report downloads cannot escape configured traces/reports directories."""
    candidate = Path(raw_path).resolve()
    allowed_roots = (settings.reports_dir.resolve(), settings.traces_dir.resolve())
    for root in allowed_roots:
        try:
            candidate.relative_to(root)
            return candidate
        except ValueError:
            continue
    raise PlatformError(
        "Report path is outside allowed artifact directories.",
        status_code=403,
        code="forbidden_artifact_path",
    )


@router.get("", response_model=ReportsListResponse)
async def list_reports(
    repo: ExperimentRepository = Depends(get_repository),
    _: AuthenticatedUser = Depends(require_permission("reports:read")),
) -> ReportsListResponse:
    rows = await repo.list_reports()
    return ReportsListResponse(
        reports=[
            ReportItem(
                id=r.id,
                experiment_id=r.experiment_id,
                report_type=r.report_type,
                file_path=r.file_path,
                filename=Path(r.file_path).name,
                created_at=r.created_at,
            )
            for r in rows
        ]
    )


@router.get("/{report_id}", response_model=ReportItem)
async def get_report(
    report_id: UUID,
    repo: ExperimentRepository = Depends(get_repository),
    _: AuthenticatedUser = Depends(require_permission("reports:read")),
) -> ReportItem:
    report = await repo.get_report(report_id)
    if not report:
        raise NotFoundError(f"Report '{report_id}' not found")
    return ReportItem(
        id=report.id,
        experiment_id=report.experiment_id,
        report_type=report.report_type,
        file_path=report.file_path,
        filename=Path(report.file_path).name,
        created_at=report.created_at,
    )


@router.get("/{report_id}/download")
async def download_report(
    report_id: UUID,
    repo: ExperimentRepository = Depends(get_repository),
    settings: Settings = Depends(get_app_settings),
    _: AuthenticatedUser = Depends(require_permission("reports:download")),
) -> FileResponse:
    report = await repo.get_report(report_id)
    if not report:
        raise NotFoundError(f"Report '{report_id}' not found")
    target = _resolve_safe_artifact_path(report.file_path, settings)
    if not target.exists() or not target.is_file():
        raise NotFoundError(f"Report artifact '{target.name}' missing on disk")
    return FileResponse(path=str(target), filename=target.name)
