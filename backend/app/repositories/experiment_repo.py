"""Repository layer encapsulating all SQLAlchemy database reads and writes."""

from datetime import datetime
from decimal import Decimal
from typing import Any, Optional, Sequence
from uuid import UUID

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.base import utc_now
from app.models.entities import (
    AgentLog,
    CacheMetric,
    ContextResult,
    Experiment,
    ExperimentRun,
    ModelUsage,
    Report,
    SamplingResult,
    TokenUsage,
    ToolCall,
    ToolExecutionTrace,
)


class ExperimentRepository:
    """Data-access layer for experiments, runs, metrics, traces, logs, and reports."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_experiment_and_run(
        self,
        experiment_type: str,
        name: str,
        configuration: dict[str, Any],
        user_id: Optional[UUID] = None,
        status: str = "running",
    ) -> tuple[Experiment, ExperimentRun]:
        experiment = Experiment(
            user_id=user_id,
            experiment_type=experiment_type,
            name=name,
        )
        self.session.add(experiment)
        await self.session.flush()

        run = ExperimentRun(
            experiment_id=experiment.id,
            status=status,
            configuration=configuration,
            started_at=utc_now(),
        )
        self.session.add(run)
        await self.session.flush()
        return experiment, run

    async def update_run_status(
        self,
        run_id: UUID,
        status: str,
        completed_at: Optional[datetime] = None,
    ) -> Optional[ExperimentRun]:
        run = await self.session.get(ExperimentRun, run_id)
        if not run:
            return None
        run.status = status
        if status in {"completed", "failed", "cancelled"}:
            run.completed_at = completed_at or utc_now()
        await self.session.flush()
        return run

    async def get_run(self, run_id: UUID) -> Optional[ExperimentRun]:
        return await self.session.get(ExperimentRun, run_id)

    async def get_experiment(self, experiment_id: UUID) -> Optional[Experiment]:
        return await self.session.get(Experiment, experiment_id)

    async def log_agent_event(
        self,
        run_id: UUID,
        agent_name: str,
        event_type: str,
        metadata: Optional[dict[str, Any]] = None,
    ) -> AgentLog:
        entry = AgentLog(
            run_id=run_id,
            agent_name=agent_name,
            event_type=event_type,
            event_metadata=metadata or {},
            created_at=utc_now(),
        )
        self.session.add(entry)
        await self.session.flush()
        return entry

    async def add_model_usage(
        self,
        run_id: UUID,
        model_name: str,
        input_tokens: int,
        output_tokens: int,
        cost: Decimal,
    ) -> ModelUsage:
        usage = ModelUsage(
            run_id=run_id,
            model_name=model_name,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost=cost,
        )
        self.session.add(usage)
        await self.session.flush()
        return usage

    async def add_token_usage(
        self,
        run_id: UUID,
        predicted_tokens: int,
        actual_tokens: int,
        error_pct: float,
        actual_cost: Decimal,
        prompt_label: str,
        model_name: str,
        output_tokens: int,
    ) -> TokenUsage:
        row = TokenUsage(
            run_id=run_id,
            predicted_tokens=predicted_tokens,
            actual_tokens=actual_tokens,
            error_pct=error_pct,
            actual_cost=actual_cost,
            prompt_label=prompt_label,
            model_name=model_name,
            output_tokens=output_tokens,
        )
        self.session.add(row)
        await self.session.flush()
        return row

    async def get_token_usages(self, run_id: UUID) -> Sequence[TokenUsage]:
        stmt = select(TokenUsage).where(TokenUsage.run_id == run_id)
        return (await self.session.execute(stmt)).scalars().all()

    async def add_context_result(
        self,
        run_id: UUID,
        document_tokens: int,
        needle_position: float,
        retrieval_success: bool,
        accuracy: float,
        strategy: str,
        truncated: bool,
    ) -> ContextResult:
        row = ContextResult(
            run_id=run_id,
            document_tokens=document_tokens,
            needle_position=needle_position,
            retrieval_success=retrieval_success,
            accuracy=accuracy,
            strategy=strategy,
            truncated=truncated,
        )
        self.session.add(row)
        await self.session.flush()
        return row

    async def get_context_results(self, run_id: UUID) -> Sequence[ContextResult]:
        stmt = select(ContextResult).where(ContextResult.run_id == run_id)
        return (await self.session.execute(stmt)).scalars().all()

    async def add_sampling_result(
        self,
        run_id: UUID,
        temperature: float,
        top_p: float,
        unique_outputs: int,
        accuracy: float,
        modal_share: float,
        total_runs: int,
        input_tokens: int,
        output_tokens: int,
        duration_ms: float,
        outputs_payload: dict[str, Any],
    ) -> SamplingResult:
        row = SamplingResult(
            run_id=run_id,
            temperature=temperature,
            top_p=top_p,
            unique_outputs=unique_outputs,
            accuracy=accuracy,
            modal_share=modal_share,
            total_runs=total_runs,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            duration_ms=duration_ms,
            outputs_payload=outputs_payload,
        )
        self.session.add(row)
        await self.session.flush()
        return row

    async def get_sampling_results(self, run_id: UUID) -> Sequence[SamplingResult]:
        stmt = select(SamplingResult).where(SamplingResult.run_id == run_id)
        return (await self.session.execute(stmt)).scalars().all()

    async def add_tool_call_and_trace(
        self,
        run_id: UUID,
        tool_name: str,
        tool_call_id: str,
        arguments: dict[str, Any],
        status: str,
        round_index: int,
        result: dict[str, Any],
        duration_ms: float,
    ) -> tuple[ToolCall, ToolExecutionTrace]:
        tc = ToolCall(
            run_id=run_id,
            tool_name=tool_name,
            tool_call_id=tool_call_id,
            arguments=arguments,
            status=status,
            round_index=round_index,
        )
        self.session.add(tc)
        await self.session.flush()

        trace = ToolExecutionTrace(
            tool_call_id=tc.id,
            result=result,
            executed_at=utc_now(),
            duration_ms=duration_ms,
        )
        self.session.add(trace)
        await self.session.flush()
        return tc, trace

    async def get_tool_calls_with_traces(
        self, run_id: UUID
    ) -> list[tuple[ToolCall, Sequence[ToolExecutionTrace]]]:
        stmt = select(ToolCall).where(ToolCall.run_id == run_id).order_by(ToolCall.round_index)
        calls = (await self.session.execute(stmt)).scalars().all()
        output: list[tuple[ToolCall, Sequence[ToolExecutionTrace]]] = []
        for call in calls:
            t_stmt = select(ToolExecutionTrace).where(ToolExecutionTrace.tool_call_id == call.id)
            traces = (await self.session.execute(t_stmt)).scalars().all()
            output.append((call, traces))
        return output

    async def add_cache_metric(
        self,
        run_id: UUID,
        hits: int,
        misses: int,
        baseline_cost: Decimal,
        optimised_cost: Decimal,
        baseline_accuracy: float,
        optimised_accuracy: float,
        semantic_false_hits: int = 0,
    ) -> CacheMetric:
        row = CacheMetric(
            run_id=run_id,
            hits=hits,
            misses=misses,
            baseline_cost=baseline_cost,
            optimised_cost=optimised_cost,
            baseline_accuracy=baseline_accuracy,
            optimised_accuracy=optimised_accuracy,
            semantic_false_hits=semantic_false_hits,
        )
        self.session.add(row)
        await self.session.flush()
        return row

    async def get_cache_metrics(self, run_id: UUID) -> Sequence[CacheMetric]:
        stmt = select(CacheMetric).where(CacheMetric.run_id == run_id)
        return (await self.session.execute(stmt)).scalars().all()

    async def add_report(
        self, experiment_id: UUID, report_type: str, file_path: str
    ) -> Report:
        row = Report(
            experiment_id=experiment_id,
            report_type=report_type,
            file_path=file_path,
            created_at=utc_now(),
        )
        self.session.add(row)
        await self.session.flush()
        return row

    async def list_reports(self) -> Sequence[Report]:
        stmt = select(Report).order_by(desc(Report.created_at))
        return (await self.session.execute(stmt)).scalars().all()

    async def get_report(self, report_id: UUID) -> Optional[Report]:
        return await self.session.get(Report, report_id)

    async def get_agent_logs(self, run_id: UUID) -> Sequence[AgentLog]:
        stmt = (
            select(AgentLog)
            .where(AgentLog.run_id == run_id)
            .order_by(AgentLog.created_at.asc())
        )
        return (await self.session.execute(stmt)).scalars().all()

    async def list_recent_runs(self, limit: int = 50) -> Sequence[tuple[ExperimentRun, Experiment]]:
        stmt = (
            select(ExperimentRun, Experiment)
            .join(Experiment, ExperimentRun.experiment_id == Experiment.id)
            .order_by(desc(ExperimentRun.started_at))
            .limit(limit)
        )
        return (await self.session.execute(stmt)).all()

    async def get_dashboard_aggregates(self) -> dict[str, Any]:
        total_experiments = (
            await self.session.execute(select(func.count(ExperimentRun.id)))
        ).scalar() or 0
        completed = (
            await self.session.execute(
                select(func.count(ExperimentRun.id)).where(ExperimentRun.status == "completed")
            )
        ).scalar() or 0
        failed = (
            await self.session.execute(
                select(func.count(ExperimentRun.id)).where(ExperimentRun.status == "failed")
            )
        ).scalar() or 0
        running = (
            await self.session.execute(
                select(func.count(ExperimentRun.id)).where(ExperimentRun.status == "running")
            )
        ).scalar() or 0

        token_sums = (
            await self.session.execute(
                select(
                    func.coalesce(func.sum(ModelUsage.input_tokens), 0),
                    func.coalesce(func.sum(ModelUsage.output_tokens), 0),
                    func.coalesce(func.sum(ModelUsage.cost), 0),
                )
            )
        ).one()
        total_tokens = int(token_sums[0]) + int(token_sums[1])
        total_spend = float(token_sums[2] or 0.0)

        cache_sums = (
            await self.session.execute(
                select(
                    func.coalesce(func.sum(CacheMetric.hits), 0),
                    func.coalesce(func.sum(CacheMetric.misses), 0),
                    func.coalesce(func.sum(CacheMetric.baseline_cost), 0),
                    func.coalesce(func.sum(CacheMetric.optimised_cost), 0),
                )
            )
        ).one()
        hits = int(cache_sums[0])
        misses = int(cache_sums[1])
        total_cache_reqs = hits + misses
        cache_hit_rate = round((hits / total_cache_reqs) * 100.0, 2) if total_cache_reqs > 0 else 0.0
        baseline_cost = float(cache_sums[2] or 0.0)
        optimised_cost = float(cache_sums[3] or 0.0)
        cost_savings = round(max(0.0, baseline_cost - optimised_cost), 6)

        runs_with_times = (
            await self.session.execute(
                select(ExperimentRun.started_at, ExperimentRun.completed_at).where(
                    ExperimentRun.completed_at.is_not(None)
                )
            )
        ).all()
        durations_ms = [
            max(0.0, (completed_at - started_at).total_seconds() * 1000.0)
            for started_at, completed_at in runs_with_times
            if started_at and completed_at
        ]
        avg_duration_ms = round(sum(durations_ms) / len(durations_ms), 2) if durations_ms else 0.0

        return {
            "total_experiments": total_experiments,
            "completed_experiments": completed,
            "failed_experiments": failed,
            "running_experiments": running,
            "total_tokens": total_tokens,
            "total_api_spend_usd": round(total_spend, 6),
            "cache_hit_rate_pct": cache_hit_rate,
            "cost_savings_usd": cost_savings,
            "avg_execution_duration_ms": avg_duration_ms,
        }
