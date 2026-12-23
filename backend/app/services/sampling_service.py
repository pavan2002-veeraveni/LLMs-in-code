"""Module 3 Service: Sampling Parameters (temperature & top_p) and Determinism Study."""

import re
from collections import Counter

from app.schemas.sampling import SamplingConfigSummary
from app.services.llm_service import LLMService


class SamplingService:
    """Evaluates output diversity, modal share, and objective accuracy across sampling configs."""

    def __init__(self, llm_service: LLMService) -> None:
        self.llm_service = llm_service

    async def evaluate_configuration(
        self,
        model: str,
        temperature: float,
        top_p: float,
        repetitions: int,
        diversity_prompt: str,
        objective_prompt: str,
        expected_objective_answer: str,
    ) -> tuple[SamplingConfigSummary, list[str], int, int, float]:
        diversity_outputs: list[str] = []
        correct_count = 0
        total_in = 0
        total_out = 0
        total_duration = 0.0
        total_cost = 0.0

        for idx in range(repetitions):
            div_res = await self.llm_service.chat_completion(
                messages=[{"role": "user", "content": diversity_prompt}],
                model=model,
                temperature=temperature,
                top_p=top_p,
                max_tokens=120,
                seed=idx + int(temperature * 100) + int(top_p * 10),
            )
            diversity_outputs.append(div_res.content.strip())
            total_in += div_res.prompt_tokens
            total_out += div_res.completion_tokens
            total_duration += div_res.duration_ms
            total_cost += div_res.cost_usd

            obj_res = await self.llm_service.chat_completion(
                messages=[{"role": "user", "content": objective_prompt}],
                model=model,
                temperature=temperature,
                top_p=top_p,
                max_tokens=30,
                seed=1000 + idx + int(temperature * 100) + int(top_p * 10),
            )
            total_in += obj_res.prompt_tokens
            total_out += obj_res.completion_tokens
            total_duration += obj_res.duration_ms
            total_cost += obj_res.cost_usd

            extracted = re.findall(r"\d+", obj_res.content.strip())
            if extracted and extracted[0] == expected_objective_answer.strip():
                correct_count += 1

        counts = Counter(diversity_outputs)
        unique_outputs = len(counts)
        modal_share = round(max(counts.values()) / max(repetitions, 1), 4)
        unique_rate = round(unique_outputs / max(repetitions, 1), 4)
        accuracy = round(correct_count / max(repetitions, 1), 4)

        summary = SamplingConfigSummary(
            temperature=temperature,
            top_p=top_p,
            total_runs=repetitions,
            unique_outputs=unique_outputs,
            unique_output_rate=unique_rate,
            modal_share=modal_share,
            accuracy=accuracy,
            input_tokens=total_in,
            output_tokens=total_out,
            duration_ms=round(total_duration, 2),
            sample_outputs=list(counts.keys())[:5],
        )
        return summary, diversity_outputs, total_in, total_out, total_cost
