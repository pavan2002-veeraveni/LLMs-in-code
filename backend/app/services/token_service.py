"""Module 1 Service: Token Accounting, Cost Estimation, and Error Evaluation."""

from decimal import Decimal
from typing import Any

from app.schemas.tokens import (
    TokenComparisonRow,
    TokenEstimateResponse,
    TokenPromptItem,
    Topic3RecomputedCost,
)
from app.services.llm_service import LLMService
from app.utils.pricing import MODEL_ENCODINGS, compute_cost_usd, get_model_prices


DEFAULT_20_PROMPTS: list[TokenPromptItem] = [
    TokenPromptItem(label="01_short_greeting", user_prompt="Say hello in one sentence."),
    TokenPromptItem(label="02_arithmetic", user_prompt="What is 144 divided by 12?"),
    TokenPromptItem(label="03_json_schema", user_prompt='Return JSON: {"status": "ok", "count": 3}.'),
    TokenPromptItem(
        label="04_python_function",
        user_prompt="Write a 5-line Python function to compute Fibonacci numbers iteratively.",
    ),
    TokenPromptItem(
        label="05_sql_query",
        user_prompt="Write a PostgreSQL query to count experiment runs grouped by status.",
    ),
    TokenPromptItem(
        label="06_unicode_multilingual",
        user_prompt="Translate 'Token accounting prevents budget surprises' into French and Japanese.",
    ),
    TokenPromptItem(
        label="07_code_review",
        user_prompt="Explain why `len(text)/4` fails as a token estimator for non-ASCII or code inputs.",
    ),
    TokenPromptItem(
        label="08_regex_pattern",
        user_prompt="Provide a regex to match UUID v4 strings and explain each capture group.",
    ),
    TokenPromptItem(
        label="09_docker_healthcheck",
        user_prompt="Give a Dockerfile HEALTHCHECK instruction for a FastAPI app on port 8000.",
    ),
    TokenPromptItem(
        label="10_redis_keying",
        user_prompt="Why must LLM response cache keys include the model name and temperature?",
    ),
    TokenPromptItem(
        label="11_system_framing",
        system_prompt="You are a strict JSON API validator. Respond concisely.",
        user_prompt="Validate that tool_call_id must match between assistant call and tool message.",
    ),
    TokenPromptItem(
        label="12_long_bullet_list",
        user_prompt="List 8 failure modes of autonomous multi-agent loops with one-line mitigations.",
    ),
    TokenPromptItem(
        label="13_markdown_table",
        user_prompt="Create a 3-column markdown table comparing temperature 0.0, 0.7, and 1.2.",
    ),
    TokenPromptItem(
        label="14_async_concurrency",
        user_prompt="Compare asyncio.gather vs sequential awaits for independent HTTP tool calls.",
    ),
    TokenPromptItem(
        label="15_sliding_window",
        user_prompt="Describe how overlapping sliding-window chunks prevent boundary fact loss.",
    ),
    TokenPromptItem(
        label="16_alembic_migration",
        user_prompt="Outline steps to add a JSONB column and index in an Alembic migration.",
    ),
    TokenPromptItem(
        label="17_security_upload",
        user_prompt="List 4 controls needed before accepting user-uploaded documents for LLM context.",
    ),
    TokenPromptItem(
        label="18_rate_limiting",
        user_prompt="Explain sliding-window rate limiting vs token-bucket rate limiting for AI APIs.",
    ),
    TokenPromptItem(
        label="19_semantic_cache_risk",
        user_prompt="Give an example where two queries have high cosine similarity but require different answers.",
    ),
    TokenPromptItem(
        label="20_dense_code_payload",
        user_prompt=(
            "Review this snippet for bugs:\n"
            "```python\n"
            "def key(msgs): return hashlib.md5(str(msgs).encode()).hexdigest()\n"
            "async def run(calls):\n"
            "  return [await exec_tool(c) for c in calls]\n"
            "```"
        ),
    ),
]


class TokenService:
    """Counts tokens, estimates USD costs, compares predicted vs actual usage."""

    def __init__(self, llm_service: LLMService) -> None:
        self.llm_service = llm_service

    def build_messages(self, item: TokenPromptItem) -> list[dict[str, Any]]:
        messages: list[dict[str, Any]] = []
        if item.system_prompt:
            messages.append({"role": "system", "content": item.system_prompt})
        messages.append({"role": "user", "content": item.user_prompt})
        return messages

    def estimate(
        self,
        model: str,
        system_prompt: str,
        user_prompt: str,
        max_output_tokens: int = 300,
    ) -> TokenEstimateResponse:
        messages = self.build_messages(
            TokenPromptItem(label="estimate", system_prompt=system_prompt, user_prompt=user_prompt)
        )
        predicted = self.llm_service.count_chat_tokens(messages, model)
        pin, pout = get_model_prices(model)
        est_in = round((predicted / 1_000_000.0) * pin, 8)
        est_out = round((max_output_tokens / 1_000_000.0) * pout, 8)
        return TokenEstimateResponse(
            model=model,
            encoding=MODEL_ENCODINGS.get(model, "o200k_base"),
            predicted_input_tokens=predicted,
            max_output_tokens=max_output_tokens,
            estimated_input_cost_usd=est_in,
            estimated_max_output_cost_usd=est_out,
            estimated_total_cost_usd=round(est_in + est_out, 8),
        )

    async def evaluate_prompt(
        self, item: TokenPromptItem, model: str, max_output_tokens: int
    ) -> TokenComparisonRow:
        messages = self.build_messages(item)
        predicted = self.llm_service.count_chat_tokens(messages, model)
        result = await self.llm_service.chat_completion(
            messages=messages,
            model=model,
            temperature=0.0,
            max_tokens=max_output_tokens,
        )
        actual = max(1, result.prompt_tokens)
        error_pct = round(abs(predicted - actual) / actual * 100.0, 2)
        actual_cost = float(compute_cost_usd(model, actual, result.completion_tokens))
        return TokenComparisonRow(
            prompt_label=item.label,
            model_name=model,
            predicted_tokens=predicted,
            actual_tokens=actual,
            output_tokens=result.completion_tokens,
            error_pct=error_pct,
            actual_cost_usd=actual_cost,
        )

    @staticmethod
    def recompute_topic3_cost(
        sampling_rows: list[dict[str, Any]], model: str = "gpt-4o-mini"
    ) -> Topic3RecomputedCost:
        """Recompute Topic 3 sampling sweep cost strictly from actual reported usage tokens."""
        total_in = sum(int(r.get("input_tokens", 0)) for r in sampling_rows)
        total_out = sum(int(r.get("output_tokens", 0)) for r in sampling_rows)
        total_calls = sum(int(r.get("total_runs", 0)) for r in sampling_rows)
        cost = compute_cost_usd(model, total_in, total_out) if total_calls > 0 else Decimal("0")
        return Topic3RecomputedCost(
            total_calls=total_calls,
            total_input_tokens=total_in,
            total_output_tokens=total_out,
            recomputed_cost_usd=float(cost),
            note=(
                "Recomputed from actual SamplingResult prompt/completion tokens in database"
                if total_calls > 0
                else "No Topic 3 sampling runs recorded yet; execute Sampling Study to populate actuals."
            ),
        )
