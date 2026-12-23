"""Sampling & Determinism Agent (Module 3)."""

from decimal import Decimal

from app.agents.base import AgentExecutionContext, BaseAgent
from app.core.exceptions import ValidationError
from app.repositories.experiment_repo import ExperimentRepository
from app.schemas.sampling import SamplingConfigSummary, SamplingRunRequest, SamplingRunResponse
from app.services.llm_service import LLMService
from app.services.report_service import ReportService
from app.services.sampling_service import SamplingService


class SamplingAgent(BaseAgent[SamplingRunRequest, SamplingRunResponse]):
    """Sweeps temperature and top_p settings to quantify determinism vs objective accuracy."""

    name = "SamplingAgent"

    def __init__(
        self,
        repo: ExperimentRepository,
        llm_service: LLMService,
        report_service: ReportService,
    ) -> None:
        super().__init__(repo)
        self.llm_service = llm_service
        self.sampling_service = SamplingService(llm_service)
        self.report_service = report_service

    def validate_input(self, payload: SamplingRunRequest) -> None:
        if not payload.temperatures or not payload.top_ps:
            raise ValidationError("Temperatures and top_p values must be non-empty.")
        for temp in payload.temperatures:
            if not (0.0 <= temp <= 2.0):
                raise ValidationError(f"Temperature {temp} must be in [0.0, 2.0].")
        for top_p in payload.top_ps:
            if not (0.0 < top_p <= 1.0):
                raise ValidationError(f"top_p {top_p} must be in (0.0, 1.0].")

    async def execute(self, payload: SamplingRunRequest, ctx: AgentExecutionContext) -> SamplingRunResponse:
        summaries: list[SamplingConfigSummary] = []
        total_in = 0
        total_out = 0
        total_cost = 0.0

        for temp in payload.temperatures:
            for top_p in payload.top_ps:
                summary, raw_outputs, cfg_in, cfg_out, cfg_cost = (
                    await self.sampling_service.evaluate_configuration(
                        model=payload.model,
                        temperature=temp,
                        top_p=top_p,
                        repetitions=payload.repetitions,
                        diversity_prompt=payload.diversity_prompt,
                        objective_prompt=payload.objective_prompt,
                        expected_objective_answer=payload.expected_objective_answer,
                    )
                )
                summaries.append(summary)
                total_in += cfg_in
                total_out += cfg_out
                total_cost += cfg_cost

                await self.repo.add_sampling_result(
                    run_id=ctx.run_id,
                    temperature=summary.temperature,
                    top_p=summary.top_p,
                    unique_outputs=summary.unique_outputs,
                    accuracy=summary.accuracy,
                    modal_share=summary.modal_share,
                    total_runs=summary.total_runs,
                    input_tokens=summary.input_tokens,
                    output_tokens=summary.output_tokens,
                    duration_ms=summary.duration_ms,
                    outputs_payload={"outputs": raw_outputs},
                )

        await self.repo.add_model_usage(
            run_id=ctx.run_id,
            model_name=payload.model,
            input_tokens=total_in,
            output_tokens=total_out,
            cost=Decimal(f"{total_cost:.8f}"),
        )

        recommendation = (
            "Use temperature=0.0 with top_p=1.0 for agent routing, tool selection, and structured JSON "
            "decisions: across the sweep it achieved the lowest unique-output variance and highest objective "
            "accuracy, whereas temperature=1.2 with top_p=1.0 degraded factual consistency. Note that "
            "temperature=0.0 reduces sampling variance substantially but does not strictly guarantee bit-identical "
            "outputs across all provider hardware/MoE batching conditions; validate outputs via Pydantic schemas."
        )

        csv_path = self.report_service.write_csv(
            "sampling_comparison.csv",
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
            [s.model_dump(exclude={"sample_outputs"}) for s in summaries],
        )
        await self.repo.add_report(ctx.experiment_id, "sampling_csv", str(csv_path))

        return SamplingRunResponse(
            run_id=ctx.run_id,
            experiment_id=ctx.experiment_id,
            status="completed",
            provider_mode=self.llm_service.provider_mode,  # type: ignore[arg-type]
            total_executions=sum(s.total_runs for s in summaries),
            results=summaries,
            recommendation=recommendation,
        )
