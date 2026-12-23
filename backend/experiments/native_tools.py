"""
Topic 6 — Task 4: Native Function Calling with Parallel Tool Execution.
"""

import asyncio
from typing import Any

from app.core.config import get_settings
from app.services.llm_service import LLMService
from app.services.report_service import ReportService
from app.services.tool_service import TOOL_SPECS, ToolService, fx, get_weather

SPECS = TOOL_SPECS
REGISTRY = {"get_weather": get_weather, "fx": fx}


async def chat(
    goal: str = "Get the weather in Chennai and convert 250 USD into INR.",
    model: str = "gpt-4o-mini",
    max_rounds: int = 5,
) -> dict[str, Any]:
    settings = get_settings()
    llm = LLMService(settings)
    svc = ToolService(llm)
    reporter = ReportService(settings)

    outcome = await svc.run_tool_loop(goal=goal, model=model, max_rounds=max_rounds)
    reporter.write_trace_json("native_tool_calling.json", outcome["structured_trace"])
    return outcome


if __name__ == "__main__":
    res = asyncio.run(chat())
    mode = res["structured_trace"]["provider_mode"]
    print(f"Provider Mode: {mode} | Parallel Batch: {res['parallel_batch_detected']}")
    print("Final Answer:", res["final_answer"])
    for tc in res["tool_calls"]:
        print(f"  round={tc.round_index} id={tc.tool_call_id} tool={tc.tool_name} args={tc.arguments} result={tc.result}")
