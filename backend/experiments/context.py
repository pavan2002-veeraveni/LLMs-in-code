"""
Topic 6 — Task 2: Context Window Under Pressure & Sliding-Window Summarisation.
Extends starter context.py with token-aware haystack generation, 4x3 grid evaluation,
sliding-window chunking, and map-reduce summarisation.
"""

import asyncio
from typing import Any

from app.core.config import get_settings
from app.services.context_service import DEFAULT_FILLER, ContextService
from app.services.llm_service import LLMService
from app.services.report_service import ReportService

NEEDLE = "The internal build code for release 7 is ORCHID-4417."
QUESTION = "What is the internal build code for release 7?"
EXPECTED = "ORCHID-4417"


def haystack(filler: str, tokens: int, position: float, model: str = "gpt-4o-mini") -> str:
    """Build a token-exact haystack using tiktoken rather than a fixed word-to-token ratio."""
    svc = ContextService(LLMService(get_settings()))
    text, _ = svc.build_token_aware_haystack(filler, tokens, position, NEEDLE, model)
    return text


async def run_context_grid(model: str = "gpt-4o-mini") -> dict[str, Any]:
    settings = get_settings()
    llm = LLMService(settings)
    svc = ContextService(llm)
    reporter = ReportService(settings)

    sizes = (2000, 8000, 32000, 100000)
    positions = (0.05, 0.5, 0.95)
    rows: list[dict[str, Any]] = []

    for size in sizes:
        for pos in positions:
            text, actual_tokens = svc.build_token_aware_haystack(
                DEFAULT_FILLER, size, pos, NEEDLE, model
            )
            base_cell, *_ = await svc.probe_baseline(
                text, actual_tokens, pos, QUESTION, EXPECTED, model, model_context_limit=24_000
            )
            sw_cell, *_ = await svc.probe_sliding_window(
                text, actual_tokens, pos, QUESTION, EXPECTED, model, window_tokens=4000, overlap_tokens=400, model_context_limit=24_000
            )
            mr_cell, *_ = await svc.probe_map_reduce(
                text, actual_tokens, pos, QUESTION, EXPECTED, model, window_tokens=4000, model_context_limit=24_000
            )
            rows.extend([base_cell.model_dump(), sw_cell.model_dump(), mr_cell.model_dump()])

    sw_max = [r for r in rows if r["strategy"] == "sliding_window" and r["document_tokens"] >= 99000]
    sw_acc_max = round(sum(r["accuracy"] for r in sw_max) / max(len(sw_max), 1), 4)
    payload = {
        "model": model,
        "provider_mode": llm.provider_mode,
        "sliding_window_accuracy_at_max": sw_acc_max,
        "results": rows,
    }
    reporter.write_trace_json("context_experiment.json", payload)
    reporter.write_csv(
        "context_retrieval_grid.csv",
        ["strategy", "document_tokens", "needle_position", "retrieval_success", "accuracy", "truncated"],
        rows,
    )
    return payload


if __name__ == "__main__":
    out = asyncio.run(run_context_grid())
    print(f"Provider Mode: {out['provider_mode']} | Sliding-Window @100k Acc: {out['sliding_window_accuracy_at_max']:.0%}")
    for row in out["results"]:
        print(f"  {row['strategy']:15s} tokens={row['document_tokens']:6d} pos={row['needle_position']:4.2f} ok={row['retrieval_success']} trunc={row['truncated']}")
