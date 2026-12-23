"""Token Accounting Agent (Module 1)."""

from decimal import Decimal

from sqlalchemy import select

from app.agents.base import AgentExecutionContext, BaseAgent
from app.core.exceptions import BudgetExceededError, ValidationError
from app.models.entities import SamplingResult
from app.repositories.experiment_repo import ExperimentRepository
from app.schemas.tokens import TokenRunRequest, TokenRunResponse
from app.services.llm_service import LLMService
from app.services.report_service import ReportService
from app.services.token_service import DEFAULT_20_PROMPTS, TokenService


class TokenAgent(BaseAgent[TokenRunRequest, TokenRunResponse]):
    """Evaluates predicted vs actual token counts and recomputes Topic 3 costs."""

    name = "TokenAgent"

    def __init__(
        self,
        repo: ExperimentRepository,
        llm_service: LLMService,
        report_service: ReportService,
    ) -> None:
        super().__init__(repo)
        self.llm_service = llm_service
        self.token_service = TokenService(llm_service)
        self.report_service = report_service

    def validate_input(self, payload: TokenRunRequest) -> None:
        prompts = payload.prompts or (DEFAULT_20_PROMPTS if payload.use_default_20_prompts else [])
        if not prompts:
            raise ValidationError("At least one prompt is required for token accounting.")
        total_est = sum(
            self.token_service.estimate(
                model=payload.model,
                system_prompt=p.system_prompt,
                user_prompt=p.user_prompt,
                max_output_tokens=payload.max_output_tokens,
            ).estimated_total_cost_usd
            for p in prompts
        )
        if total_est > self.settings.max_run_budget_usd:
            raise BudgetExceededError(
                f"Estimated token experiment cost ${total_est:.4f} exceeds limit ${self.settings.max_run_budget_usd:.2f}"
            )

    async def execute(self, payload: TokenRunRequest, ctx: AgentExecutionContext) -> TokenRunResponse:
        prompts = payload.prompts or DEFAULT_20_PROMPTS
        rows = []
        total_in = 0
        total_out = 0
        total_cost = 0.0

        for item in prompts:
            row = await self.token_service.evaluate_prompt(
                item=item, model=payload.model, max_output_tokens=payload.max_output_tokens
            )
            rows.append(row)
            total_in += row.actual_tokens
            total_out += row.output_tokens
            total_cost += row.actual_cost_usd

            await self.repo.add_token_usage(
                run_id=ctx.run_id,
                predicted_tokens=row.predicted_tokens,
                actual_tokens=row.actual_tokens,
                error_pct=row.error_pct,
                actual_cost=Decimal(f"{row.actual_cost_usd:.8f}"),
                prompt_label=row.prompt_label,
                model_name=row.model_name,
                output_tokens=row.output_tokens,
            )

        await self.repo.add_model_usage(
            run_id=ctx.run_id,
            model_name=payload.model,
            input_tokens=total_in,
            output_tokens=total_out,
            cost=Decimal(f"{total_cost:.8f}"),
        )

        mean_error = round(sum(r.error_pct for r in rows) / max(len(rows), 1), 2)

        topic3_recomputed = None
        if payload.recompute_topic3_benchmark:
            stmt = select(SamplingResult)
            sampling_records = (await self.repo.session.execute(stmt)).scalars().all()
            topic3_recomputed = self.token_service.recompute_topic3_cost(
                [
                    {
                        "input_tokens": sr.input_tokens,
                        "output_tokens": sr.output_tokens,
                        "total_runs": sr.total_runs,
                    }
                    for sr in sampling_records
                ],
                model=payload.model,
            )

        explanation = (
            "Chat completions inject per-message framing tokens (<|start|>, role, <|end|>) and "
            "a 3-token assistant reply primer, plus occasional BPE merge differences across JSON/whitespace "
            "boundaries. Output costs cannot be predicted from input tokens alone and are billed using actual "
            "completion_tokens reported by the provider."
        )

        trace_path = self.report_service.write_trace_json(
            "token_experiment.json",
            {
                "run_id": str(ctx.run_id),
                "model": payload.model,
                "provider_mode": self.llm_service.provider_mode,
                "mean_error_pct": mean_error,
                "total_actual_cost_usd": round(total_cost, 6),
                "rows": [r.model_dump() for r in rows],
                "topic3_recomputed": topic3_recomputed.model_dump() if topic3_recomputed else None,
            },
        )
        csv_path = self.report_service.write_csv(
            "token_comparison.csv",
            [
                "prompt_label",
                "model_name",
                "predicted_tokens",
                "actual_tokens",
                "output_tokens",
                "error_pct",
                "actual_cost_usd",
            ],
            [r.model_dump() for r in rows],
        )
        await self.repo.add_report(ctx.experiment_id, "token_csv", str(csv_path))
        await self.repo.add_report(ctx.experiment_id, "token_trace_json", str(trace_path))

        return TokenRunResponse(
            run_id=ctx.run_id,
            experiment_id=ctx.experiment_id,
            status="completed",
            provider_mode=self.llm_service.provider_mode,  # type: ignore[arg-type]
            mean_error_pct=mean_error,
            within_2pct_target=mean_error <= 2.0,
            total_actual_cost_usd=round(total_cost, 6),
            rows=rows,
            topic3_recomputed=topic3_recomputed,
            discrepancy_explanation=explanation,
        )
