"""
Topic 6 — Task 3: Sampling Parameters and Determinism (120-run sweep).
"""

import asyncio
from typing import Any

from app.core.config import get_settings
from app.services.llm_service import LLMService
from app.services.report_service import ReportService
from app.services.sampling_service import SamplingService

PROMPT = "List exactly three risks of autonomous agents, as a comma-separated line."
OBJECTIVE_PROMPT = (
    "Compute the exact result and reply with ONLY the integer: "
    "If an API charges $0.15 per 1M input tokens and $0.60 per 1M output tokens, "
    "how many cents does 10,000,000 input tokens cost? Answer as an integer."
)


async def sweep(runs: int = 20, model: str = "gpt-4o-mini") -> dict[str, Any]:
    settings = get_settings()
    llm = LLMService(settings)
    svc = SamplingService(llm)
    reporter = ReportService(settings)

    rows: list[dict[str, Any]] = []
    for temp in (0.0, 0.7, 1.2):
        for top_p in (1.0, 0.3):
            summary, *_ = await svc.evaluate_configuration(
                model=model,
                temperature=temp,
                top_p=top_p,
                repetitions=runs,
                diversity_prompt=PROMPT,
                objective_prompt=OBJECTIVE_PROMPT,
                expected_objective_answer="150",
            )
            rows.append(summary.model_dump(exclude={"sample_outputs"}))

    reporter.write_csv(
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
        rows,
    )
    return {"provider_mode": llm.provider_mode, "rows": rows}


if __name__ == "__main__":
    res = asyncio.run(sweep())
    print(f"Provider Mode: {res['provider_mode']}")
    for r in res["rows"]:
        print(
            f"  temp={r['temperature']:<3} top_p={r['top_p']:<3} unique={r['unique_outputs']}/{r['total_runs']} "
            f"modal_share={r['modal_share']:.0%} acc={r['accuracy']:.0%}"
        )
