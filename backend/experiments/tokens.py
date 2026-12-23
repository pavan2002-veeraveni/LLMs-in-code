"""
Topic 6 — Task 1: Token Accounting and Cost Estimation.
Extends the starter tokens.py with model-aware chat framing, 20 varied prompts,
and Topic 3 cost recomputation. Can be run standalone via `python -m experiments.tokens`.
"""

import asyncio
from typing import Any

from app.core.config import get_settings
from app.services.llm_service import LLMService
from app.services.report_service import ReportService
from app.services.token_service import DEFAULT_20_PROMPTS, TokenService
from app.utils.pricing import MODEL_PRICES_PER_1M, get_encoding_for_model

PRICES = MODEL_PRICES_PER_1M


def count(messages: list[dict[str, Any]], model: str = "gpt-4o-mini") -> int:
    """Count predicted input chat tokens using model-specific tiktoken encoding + framing."""
    enc = get_encoding_for_model(model)
    total = 0
    for m in messages:
        total += 3  # per-message framing (<|start|>, role, <|end|>)
        for k, v in m.items():
            if v is not None:
                total += len(enc.encode(str(v)))
                if k == "name":
                    total += 1
    return total + 3  # assistant reply priming


def estimate_usd(messages: list[dict[str, Any]], model: str, max_out: int = 300) -> float:
    """Estimate total input + upper-bound output USD cost before calling the API."""
    pin, pout = PRICES.get(model, PRICES["gpt-4o-mini"])
    return round(count(messages, model) / 1e6 * pin + max_out / 1e6 * pout, 8)


async def run_20_prompt_benchmark(model: str = "gpt-4o-mini", max_out: int = 300) -> dict[str, Any]:
    settings = get_settings()
    llm = LLMService(settings)
    svc = TokenService(llm)
    reporter = ReportService(settings)

    rows = []
    for item in DEFAULT_20_PROMPTS:
        row = await svc.evaluate_prompt(item, model=model, max_output_tokens=max_out)
        rows.append(row.model_dump())

    mean_err = round(sum(r["error_pct"] for r in rows) / len(rows), 2)
    total_cost = round(sum(r["actual_cost_usd"] for r in rows), 6)
    payload = {
        "model": model,
        "provider_mode": llm.provider_mode,
        "mean_error_pct": mean_err,
        "within_2pct_target": mean_err <= 2.0,
        "total_actual_cost_usd": total_cost,
        "rows": rows,
    }
    reporter.write_trace_json("token_experiment.json", payload)
    reporter.write_csv(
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
        rows,
    )
    return payload


if __name__ == "__main__":
    result = asyncio.run(run_20_prompt_benchmark())
    print(f"Provider Mode: {result['provider_mode']} | Mean Error: {result['mean_error_pct']}% | Total Cost: ${result['total_actual_cost_usd']}")
    for r in result["rows"]:
        print(f"  {r['prompt_label']:25s} pred={r['predicted_tokens']:4d} actual={r['actual_tokens']:4d} err={r['error_pct']:5.2f}% cost=${r['actual_cost_usd']:.6f}")
