"""Module 4 Service: Native Function Calling with Parallel Tool Execution and Trace Capture."""

import asyncio
import json
import time
from datetime import datetime, timezone
from typing import Any, Callable

from pydantic import BaseModel, Field, ValidationError as PydanticValidationError

from app.schemas.tools import ToolComparisonMetric, ToolTraceItem
from app.services.llm_service import LLMService


class WeatherArgs(BaseModel):
    city: str = Field(..., min_length=1, max_length=100)


class FxArgs(BaseModel):
    amount: float = Field(..., gt=0)
    frm: str = Field(..., min_length=3, max_length=3)
    to: str = Field(..., min_length=3, max_length=3)


def get_weather(city: str) -> dict[str, Any]:
    """Mock weather provider clearly labeled as offline deterministic test data."""
    mock_cities = {
        "chennai": {"c": 31, "cond": "partly cloudy"},
        "london": {"c": 14, "cond": "overcast"},
        "tokyo": {"c": 19, "cond": "clear"},
    }
    entry = mock_cities.get(city.strip().lower(), {"c": 21, "cond": "clear"})
    return {
        "city": city,
        "c": entry["c"],
        "cond": entry["cond"],
        "provider": "mock_offline_weather",
    }


def fx(amount: float, frm: str, to: str) -> dict[str, Any]:
    """Mock exchange-rate provider clearly labeled as offline test data."""
    rates = {
        ("USD", "INR"): 83.2,
        ("EUR", "USD"): 1.08,
        ("GBP", "USD"): 1.27,
        ("USD", "EUR"): 0.926,
    }
    frm_u = frm.upper()
    to_u = to.upper()
    rate = rates.get((frm_u, to_u), 1.0)
    return {
        "amount": amount,
        "frm": frm_u,
        "to": to_u,
        "rate": rate,
        "result": round(amount * rate, 2),
        "provider": "mock_offline_fx",
    }


TOOL_SPECS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": "Get current weather for a city (mock offline provider)",
            "parameters": {
                "type": "object",
                "properties": {"city": {"type": "string"}},
                "required": ["city"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "fx",
            "description": "Convert currency amount between two 3-letter currency codes (mock offline provider)",
            "parameters": {
                "type": "object",
                "properties": {
                    "amount": {"type": "number"},
                    "frm": {"type": "string"},
                    "to": {"type": "string"},
                },
                "required": ["amount", "frm", "to"],
            },
        },
    },
]


class ToolRegistry:
    """Allowlisted, schema-validated registry of callable tools."""

    def __init__(self) -> None:
        self._handlers: dict[str, tuple[Callable[..., dict[str, Any]], type[BaseModel]]] = {
            "get_weather": (get_weather, WeatherArgs),
            "fx": (fx, FxArgs),
        }

    def is_allowed(self, tool_name: str) -> bool:
        return tool_name in self._handlers

    def list_tools(self) -> list[dict[str, Any]]:
        return TOOL_SPECS

    def validate_and_execute(self, tool_name: str, raw_arguments: str) -> tuple[str, dict[str, Any], dict[str, Any]]:
        if not self.is_allowed(tool_name):
            return (
                "rejected",
                {},
                {"error": f"Tool '{tool_name}' is not in the allowlist registry"},
            )
        try:
            parsed_args = json.loads(raw_arguments or "{}")
        except json.JSONDecodeError as exc:
            return "invalid_json", {}, {"error": f"Malformed JSON arguments: {exc}"}

        handler, schema_cls = self._handlers[tool_name]
        try:
            validated = schema_cls.model_validate(parsed_args)
        except PydanticValidationError as exc:
            return "validation_error", parsed_args, {"error": exc.errors()}

        result = handler(**validated.model_dump())
        return "success", validated.model_dump(), result


class ToolService:
    """Executes multi-round native tool calling with concurrent tool batching."""

    def __init__(self, llm_service: LLMService) -> None:
        self.llm_service = llm_service
        self.registry = ToolRegistry()

    async def _execute_single_call(
        self, round_index: int, tool_call_id: str, tool_name: str, raw_arguments: str
    ) -> ToolTraceItem:
        started = time.perf_counter()

        def _run() -> tuple[str, dict[str, Any], dict[str, Any]]:
            return self.registry.validate_and_execute(tool_name, raw_arguments)

        status, validated_args, result = await asyncio.to_thread(_run)
        duration_ms = round((time.perf_counter() - started) * 1000.0, 3)
        return ToolTraceItem(
            round_index=round_index,
            tool_call_id=tool_call_id,
            tool_name=tool_name,
            arguments=validated_args,
            status=status,
            result=result,
            duration_ms=duration_ms,
            executed_at=datetime.now(timezone.utc),
        )

    async def run_tool_loop(
        self, goal: str, model: str, max_rounds: int = 5
    ) -> dict[str, Any]:
        messages: list[dict[str, Any]] = [{"role": "user", "content": goal}]
        trace_events: list[dict[str, Any]] = []
        collected_calls: list[ToolTraceItem] = []
        parallel_batch_detected = False
        total_in = 0
        total_out = 0
        total_cost = 0.0
        final_answer = "round limit reached"
        rounds_used = 0

        for round_index in range(1, max_rounds + 1):
            rounds_used = round_index
            res = await self.llm_service.chat_completion(
                messages=messages,
                model=model,
                tools=self.registry.list_tools(),
                temperature=0.0,
                max_tokens=400,
            )
            total_in += res.prompt_tokens
            total_out += res.completion_tokens
            total_cost += res.cost_usd
            messages.append(res.raw_message)

            if not res.tool_calls:
                final_answer = res.content
                trace_events.append(
                    {
                        "round": round_index,
                        "type": "assistant_final",
                        "content": final_answer,
                    }
                )
                break

            if len(res.tool_calls) > 1:
                parallel_batch_detected = True

            trace_events.append(
                {
                    "round": round_index,
                    "type": "assistant_tool_calls",
                    "parallel": len(res.tool_calls) > 1,
                    "tool_calls": [
                        {
                            "id": tc.id,
                            "name": tc.name,
                            "arguments": tc.arguments,
                        }
                        for tc in res.tool_calls
                    ],
                }
            )

            # Execute all tool calls in this assistant response concurrently
            tasks = [
                self._execute_single_call(round_index, tc.id, tc.name, tc.arguments)
                for tc in res.tool_calls
            ]
            batch_results = await asyncio.gather(*tasks)

            for item in batch_results:
                collected_calls.append(item)
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": item.tool_call_id,
                        "content": json.dumps(item.result),
                    }
                )
                trace_events.append(
                    {
                        "round": round_index,
                        "type": "tool_result",
                        "tool_call_id": item.tool_call_id,
                        "tool_name": item.tool_name,
                        "status": item.status,
                        "result": item.result,
                        "duration_ms": item.duration_ms,
                    }
                )

        structured_trace = {
            "goal": goal,
            "model": model,
            "provider_mode": self.llm_service.provider_mode,
            "rounds_used": rounds_used,
            "parallel_batch_detected": parallel_batch_detected,
            "events": trace_events,
            "final_answer": final_answer,
        }

        return {
            "final_answer": final_answer,
            "rounds_used": rounds_used,
            "parallel_batch_detected": parallel_batch_detected,
            "tool_calls": collected_calls,
            "structured_trace": structured_trace,
            "input_tokens": total_in,
            "output_tokens": total_out,
            "cost_usd": total_cost,
            "comparison": self.native_vs_hand_parsed_comparison(),
        }

    @staticmethod
    def native_vs_hand_parsed_comparison() -> list[ToolComparisonMetric]:
        return [
            ToolComparisonMetric(
                dimension="Reliability",
                native_function_calling="Schema-constrained by provider API; eliminates markdown fence/brace parse failures.",
                hand_parsed_json="Fragile regex/json.loads extraction; breaks on prose wrappers or partial JSON.",
            ),
            ToolComparisonMetric(
                dimension="Token Overhead",
                native_function_calling="Tools passed once in dedicated `tools` parameter; concise `tool_calls` output.",
                hand_parsed_json="Requires verbose few-shot JSON instructions in system prompt on every request.",
            ),
            ToolComparisonMetric(
                dimension="Parallelism & Mapping",
                native_function_calling="First-class multiple `tool_calls` with unique `tool_call_id` per invocation.",
                hand_parsed_json="Must invent custom IDs and array parsers; prone to result-to-call mismatch.",
            ),
            ToolComparisonMetric(
                dimension="Code Complexity & Error Handling",
                native_function_calling="Clean dispatch loop + Pydantic arg validation; no brittle string scraping.",
                hand_parsed_json="Requires retry prompts, markdown stripping, and fallback regex heuristics.",
            ),
        ]
