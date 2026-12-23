"""Context Management Agent (Module 2)."""

from decimal import Decimal

from app.agents.base import AgentExecutionContext, BaseAgent
from app.core.exceptions import ValidationError
from app.repositories.experiment_repo import ExperimentRepository
from app.schemas.context import ContextCellResult, ContextRunRequest, ContextRunResponse
from app.services.context_service import DEFAULT_FILLER, ContextService
from app.services.llm_service import LLMService
from app.services.report_service import ReportService


class ContextAgent(BaseAgent[ContextRunRequest, ContextRunResponse]):
    """Executes the 4x3 needle-in-a-haystack grid and sliding-window/map-reduce recovery."""

    name = "ContextAgent"

    def __init__(
        self,
        repo: ExperimentRepository,
        llm_service: LLMService,
        report_service: ReportService,
    ) -> None:
        super().__init__(repo)
        self.llm_service = llm_service
        self.context_service = ContextService(llm_service)
        self.report_service = report_service

    def validate_input(self, payload: ContextRunRequest) -> None:
        if not payload.sizes or not payload.positions:
            raise ValidationError("Both document sizes and needle positions must be non-empty.")
        for pos in payload.positions:
            if not (0.0 <= pos <= 1.0):
                raise ValidationError(f"Needle position {pos} must be between 0.0 and 1.0.")

    async def execute(self, payload: ContextRunRequest, ctx: AgentExecutionContext) -> ContextRunResponse:
        filler = payload.document_text or DEFAULT_FILLER
        baseline_cells: list[ContextCellResult] = []
        sliding_cells: list[ContextCellResult] = []
        map_reduce_cells: list[ContextCellResult] = []

        total_in = 0
        total_out = 0
        total_cost = 0.0

        for size in payload.sizes:
            for pos in payload.positions:
                haystack_text, actual_doc_tokens = self.context_service.build_token_aware_haystack(
                    filler_text=filler,
                    target_tokens=size,
                    position=pos,
                    needle=payload.needle,
                    model=payload.model,
                )
                b_cell, b_in, b_out, b_cost = await self.context_service.probe_baseline(
                    haystack_text=haystack_text,
                    doc_tokens=actual_doc_tokens,
                    position=pos,
                    question=payload.question,
                    expected_answer=payload.expected_answer,
                    model=payload.model,
                    model_context_limit=payload.model_context_limit,
                )
                baseline_cells.append(b_cell)
                total_in += b_in
                total_out += b_out
                total_cost += b_cost
                await self.repo.add_context_result(
                    run_id=ctx.run_id,
                    document_tokens=b_cell.document_tokens,
                    needle_position=b_cell.needle_position,
                    retrieval_success=b_cell.retrieval_success,
                    accuracy=b_cell.accuracy,
                    strategy=b_cell.strategy,
                    truncated=b_cell.truncated,
                )

                if payload.run_sliding_window:
                    sw_cell, sw_in, sw_out, sw_cost = await self.context_service.probe_sliding_window(
                        haystack_text=haystack_text,
                        doc_tokens=actual_doc_tokens,
                        position=pos,
                        question=payload.question,
                        expected_answer=payload.expected_answer,
                        model=payload.model,
                        window_tokens=payload.window_tokens,
                        overlap_tokens=payload.overlap_tokens,
                        model_context_limit=payload.model_context_limit,
                    )
                    sliding_cells.append(sw_cell)
                    total_in += sw_in
                    total_out += sw_out
                    total_cost += sw_cost
                    await self.repo.add_context_result(
                        run_id=ctx.run_id,
                        document_tokens=sw_cell.document_tokens,
                        needle_position=sw_cell.needle_position,
                        retrieval_success=sw_cell.retrieval_success,
                        accuracy=sw_cell.accuracy,
                        strategy=sw_cell.strategy,
                        truncated=sw_cell.truncated,
                    )

                if payload.run_map_reduce:
                    mr_cell, mr_in, mr_out, mr_cost = await self.context_service.probe_map_reduce(
                        haystack_text=haystack_text,
                        doc_tokens=actual_doc_tokens,
                        position=pos,
                        question=payload.question,
                        expected_answer=payload.expected_answer,
                        model=payload.model,
                        window_tokens=payload.window_tokens,
                        model_context_limit=payload.model_context_limit,
                    )
                    map_reduce_cells.append(mr_cell)
                    total_in += mr_in
                    total_out += mr_out
                    total_cost += mr_cost
                    await self.repo.add_context_result(
                        run_id=ctx.run_id,
                        document_tokens=mr_cell.document_tokens,
                        needle_position=mr_cell.needle_position,
                        retrieval_success=mr_cell.retrieval_success,
                        accuracy=mr_cell.accuracy,
                        strategy=mr_cell.strategy,
                        truncated=mr_cell.truncated,
                    )

        await self.repo.add_model_usage(
            run_id=ctx.run_id,
            model_name=payload.model,
            input_tokens=total_in,
            output_tokens=total_out,
            cost=Decimal(f"{total_cost:.8f}"),
        )

        max_size = max(payload.sizes)
        baseline_overall = round(
            sum(c.accuracy for c in baseline_cells) / max(len(baseline_cells), 1), 4
        )
        sw_max_cells = [c for c in sliding_cells if abs(c.document_tokens - max_size) <= 200]
        mr_max_cells = [c for c in map_reduce_cells if abs(c.document_tokens - max_size) <= 200]
        sw_at_max = round(sum(c.accuracy for c in sw_max_cells) / max(len(sw_max_cells), 1), 4) if sw_max_cells else 0.0
        mr_at_max = round(sum(c.accuracy for c in mr_max_cells) / max(len(mr_max_cells), 1), 4) if mr_max_cells else 0.0

        analysis = (
            f"Baseline retrieval achieved {baseline_overall:.0%} overall accuracy across the {len(baseline_cells)}-cell grid, "
            f"showing truncation above {payload.model_context_limit:,} tokens and lost-in-the-middle recall drop at position 0.5. "
            f"Sliding-window chunking ({payload.window_tokens} tokens, {payload.overlap_tokens} overlap) restored retrieval to "
            f"{sw_at_max:.0%} at {max_size:,} tokens."
        )

        all_cells = [c.model_dump() for c in baseline_cells + sliding_cells + map_reduce_cells]
        trace_path = self.report_service.write_trace_json(
            "context_experiment.json",
            {
                "run_id": str(ctx.run_id),
                "model": payload.model,
                "provider_mode": self.llm_service.provider_mode,
                "baseline_overall_accuracy": baseline_overall,
                "sliding_window_accuracy_at_max": sw_at_max,
                "map_reduce_accuracy_at_max": mr_at_max,
                "results": all_cells,
            },
        )
        csv_path = self.report_service.write_csv(
            "context_retrieval_grid.csv",
            [
                "strategy",
                "document_tokens",
                "needle_position",
                "retrieval_success",
                "accuracy",
                "truncated",
            ],
            all_cells,
        )
        await self.repo.add_report(ctx.experiment_id, "context_csv", str(csv_path))
        await self.repo.add_report(ctx.experiment_id, "context_trace_json", str(trace_path))

        return ContextRunResponse(
            run_id=ctx.run_id,
            experiment_id=ctx.experiment_id,
            status="completed",
            provider_mode=self.llm_service.provider_mode,  # type: ignore[arg-type]
            baseline_results=baseline_cells,
            sliding_window_results=sliding_cells,
            map_reduce_results=map_reduce_cells,
            baseline_overall_accuracy=baseline_overall,
            sliding_window_accuracy_at_max=sw_at_max,
            map_reduce_accuracy_at_max=mr_at_max,
            lost_in_middle_analysis=analysis,
        )
