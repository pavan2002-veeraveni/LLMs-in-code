"""Native Tool Calling Agent (Module 4)."""

from decimal import Decimal

from app.agents.base import AgentExecutionContext, BaseAgent
from app.core.exceptions import ValidationError
from app.repositories.experiment_repo import ExperimentRepository
from app.schemas.tools import ToolRunRequest, ToolRunResponse
from app.services.llm_service import LLMService
from app.services.report_service import ReportService
from app.services.tool_service import ToolService


class ToolCallingAgent(BaseAgent[ToolRunRequest, ToolRunResponse]):
    """Orchestrates native function calling with parallel tool execution and trace persistence."""

    name = "ToolCallingAgent"

    def __init__(
        self,
        repo: ExperimentRepository,
        llm_service: LLMService,
        report_service: ReportService,
    ) -> None:
        super().__init__(repo)
        self.llm_service = llm_service
        self.tool_service = ToolService(llm_service)
        self.report_service = report_service

    def validate_input(self, payload: ToolRunRequest) -> None:
        if not payload.goal.strip():
            raise ValidationError("Tool calling goal cannot be empty.")

    async def execute(self, payload: ToolRunRequest, ctx: AgentExecutionContext) -> ToolRunResponse:
        outcome = await self.tool_service.run_tool_loop(
            goal=payload.goal,
            model=payload.model,
            max_rounds=min(payload.max_rounds, ctx.max_rounds),
        )

        for tc in outcome["tool_calls"]:
            await self.repo.add_tool_call_and_trace(
                run_id=ctx.run_id,
                tool_name=tc.tool_name,
                tool_call_id=tc.tool_call_id,
                arguments=tc.arguments,
                status=tc.status,
                round_index=tc.round_index,
                result=tc.result,
                duration_ms=tc.duration_ms,
            )

        await self.repo.add_model_usage(
            run_id=ctx.run_id,
            model_name=payload.model,
            input_tokens=outcome["input_tokens"],
            output_tokens=outcome["output_tokens"],
            cost=Decimal(f"{outcome['cost_usd']:.8f}"),
        )

        trace_payload = dict(outcome["structured_trace"])
        trace_payload["run_id"] = str(ctx.run_id)
        trace_path = self.report_service.write_trace_json("native_tool_calling.json", trace_payload)
        await self.repo.add_report(ctx.experiment_id, "tool_trace_json", str(trace_path))

        return ToolRunResponse(
            run_id=ctx.run_id,
            experiment_id=ctx.experiment_id,
            status="completed",
            provider_mode=self.llm_service.provider_mode,  # type: ignore[arg-type]
            goal=payload.goal,
            final_answer=outcome["final_answer"],
            rounds_used=outcome["rounds_used"],
            parallel_batch_detected=outcome["parallel_batch_detected"],
            tool_calls=outcome["tool_calls"],
            structured_trace=trace_payload,
            comparison=outcome["comparison"],
        )
