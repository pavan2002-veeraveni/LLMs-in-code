"""Reports listing, metadata retrieval, and durable download endpoints."""

import csv
import io
import json
from pathlib import Path
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse, Response
from sqlalchemy import desc, select

from app.api.deps import get_app_settings, get_repository
from app.core.config import Settings
from app.core.exceptions import NotFoundError, PlatformError
from app.core.security import AuthenticatedUser, require_permission
from app.models.entities import ExperimentRun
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


def _to_csv_bytes(fieldnames: list[str], rows: list[dict[str, Any]]) -> bytes:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=fieldnames)
    writer.writeheader()
    for row in rows:
        writer.writerow({k: row.get(k, "") for k in fieldnames})
    return buf.getvalue().encode("utf-8")


async def _rebuild_report_from_db(
    repo: ExperimentRepository, experiment_id: UUID, report_type: str
) -> tuple[bytes, str] | None:
    """
    Reconstruct CSV/JSON report artifacts directly from PostgreSQL when ephemeral
    serverless storage (/tmp) does not hold the original file.
    """
    run = (
        await repo.session.execute(
            select(ExperimentRun)
            .where(ExperimentRun.experiment_id == experiment_id)
            .order_by(desc(ExperimentRun.started_at))
            .limit(1)
        )
    ).scalar_one_or_none()
    if not run:
        return None

    if report_type in ("token_csv", "token_trace_json"):
        usages = await repo.get_token_usages(run.id)
        rows = [
            {
                "prompt_label": u.prompt_label,
                "model_name": u.model_name,
                "predicted_tokens": u.predicted_tokens,
                "actual_tokens": u.actual_tokens,
                "output_tokens": u.output_tokens,
                "error_pct": u.error_pct,
                "actual_cost_usd": float(u.actual_cost),
            }
            for u in usages
        ]
        if report_type == "token_csv":
            return (
                _to_csv_bytes(
                    [
                        "prompt_label",
                        "model_name",
                        "predicted_tokens",
                        "actual_tokens",
                        "output_tokens",
                        "error_pct",
                        "actual_cost_usd",
                    ],
                    rows,
                ),
                "text/csv",
            )
        mean_err = round(sum(r["error_pct"] for r in rows) / max(len(rows), 1), 2)
        payload = {
            "run_id": str(run.id),
            "reconstructed_from_db": True,
            "mean_error_pct": mean_err,
            "total_actual_cost_usd": round(sum(r["actual_cost_usd"] for r in rows), 6),
            "rows": rows,
        }
        return json.dumps(payload, indent=2, default=str).encode("utf-8"), "application/json"

    if report_type in ("context_csv", "context_trace_json"):
        items = await repo.get_context_results(run.id)
        rows = [
            {
                "strategy": c.strategy,
                "document_tokens": c.document_tokens,
                "needle_position": c.needle_position,
                "retrieval_success": c.retrieval_success,
                "accuracy": c.accuracy,
                "truncated": c.truncated,
            }
            for c in items
        ]
        if report_type == "context_csv":
            return (
                _to_csv_bytes(
                    [
                        "strategy",
                        "document_tokens",
                        "needle_position",
                        "retrieval_success",
                        "accuracy",
                        "truncated",
                    ],
                    rows,
                ),
                "text/csv",
            )
        payload = {"run_id": str(run.id), "reconstructed_from_db": True, "results": rows}
        return json.dumps(payload, indent=2, default=str).encode("utf-8"), "application/json"

    if report_type == "sampling_csv":
        items = await repo.get_sampling_results(run.id)
        rows = [
            {
                "temperature": s.temperature,
                "top_p": s.top_p,
                "total_runs": s.total_runs,
                "unique_outputs": s.unique_outputs,
                "unique_output_rate": round(s.unique_outputs / max(s.total_runs, 1), 4),
                "modal_share": s.modal_share,
                "accuracy": s.accuracy,
                "input_tokens": s.input_tokens,
                "output_tokens": s.output_tokens,
                "duration_ms": s.duration_ms,
            }
            for s in items
        ]
        return (
            _to_csv_bytes(
                [
                    "temperature",
                    "top_p",
                    "total_runs",
                    "unique_outputs",
                    "unique_output_rate",
                    "modal_share",
                    "accuracy",
                    "input_tokens",
                    "output_tokens",
                    "duration_ms",
                ],
                rows,
            ),
            "text/csv",
        )

    if report_type == "tool_trace_json":
        pairs = await repo.get_tool_calls_with_traces(run.id)
        calls = [
            {
                "round_index": call.round_index,
                "tool_call_id": call.tool_call_id,
                "tool_name": call.tool_name,
                "arguments": call.arguments,
                "status": call.status,
                "result": traces[0].result if traces else {},
                "duration_ms": traces[0].duration_ms if traces else 0.0,
            }
            for call, traces in pairs
        ]
        payload = {
            "run_id": str(run.id),
            "reconstructed_from_db": True,
            "goal": run.configuration.get("goal", ""),
            "tool_calls": calls,
        }
        return json.dumps(payload, indent=2, default=str).encode("utf-8"), "application/json"

    if report_type in ("optimisation_csv", "optimisation_trace_json"):
        metrics = await repo.get_cache_metrics(run.id)
        if not metrics:
            return None
        m = metrics[0]
        total = m.hits + m.misses
        base_cost = float(m.baseline_cost)
        opt_cost = float(m.optimised_cost)
        row = {
            "hits": m.hits,
            "misses": m.misses,
            "hit_rate_pct": round((m.hits / total) * 100.0, 2) if total else 0.0,
            "baseline_cost_usd": base_cost,
            "optimised_cost_usd": opt_cost,
            "savings_pct": round(((base_cost - opt_cost) / base_cost) * 100.0, 2) if base_cost > 0 else 0.0,
            "baseline_accuracy": m.baseline_accuracy,
            "optimised_accuracy": m.optimised_accuracy,
            "semantic_false_hits": m.semantic_false_hits,
        }
        if report_type == "optimisation_csv":
            return _to_csv_bytes(list(row.keys()), [row]), "text/csv"
        payload = {"run_id": str(run.id), "reconstructed_from_db": True, **row}
        return json.dumps(payload, indent=2, default=str).encode("utf-8"), "application/json"

    return None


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
) -> Response:
    report = await repo.get_report(report_id)
    if not report:
        raise NotFoundError(f"Report '{report_id}' not found")
    target = _resolve_safe_artifact_path(report.file_path, settings)
    if target.exists() and target.is_file():
        return FileResponse(path=str(target), filename=target.name)

    rebuilt = await _rebuild_report_from_db(repo, report.experiment_id, report.report_type)
    if rebuilt is not None:
        content, media_type = rebuilt
        return Response(
            content=content,
            media_type=media_type,
            headers={"Content-Disposition": f'attachment; filename="{target.name}"'},
        )
    raise NotFoundError(f"Report artifact '{target.name}' missing on disk")
