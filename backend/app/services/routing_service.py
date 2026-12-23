"""Configurable model routing policy for cost optimisation."""

from dataclasses import dataclass, field
from typing import Any


@dataclass
class RoutingPolicy:
    small_model: str = "gpt-4o-mini"
    large_model: str = "gpt-4o"
    complexity_char_threshold: int = 280
    hard_keywords: tuple[str, ...] = (
        "prove",
        "plan",
        "refactor",
        "why",
        "architect",
        "derive",
        "trade-off",
        "compare",
    )


@dataclass
class RoutingDecision:
    selected_model: str
    tier: str  # "small" | "large"
    reason: str


class RoutingService:
    """Routes simple queries to a small model and complex reasoning tasks to a large model."""

    def __init__(self, policy: RoutingPolicy | None = None) -> None:
        self.policy = policy or RoutingPolicy()

    def route(self, messages: list[dict[str, Any]], policy: RoutingPolicy | None = None) -> RoutingDecision:
        cfg = policy or self.policy
        last_content = str(messages[-1].get("content", "")) if messages else ""
        lower = last_content.lower()

        matched_keywords = [kw for kw in cfg.hard_keywords if kw in lower]
        if matched_keywords:
            return RoutingDecision(
                selected_model=cfg.large_model,
                tier="large",
                reason=f"Matched complexity keywords: {', '.join(matched_keywords)}",
            )

        if len(last_content) > cfg.complexity_char_threshold:
            return RoutingDecision(
                selected_model=cfg.large_model,
                tier="large",
                reason=f"Prompt length {len(last_content)} > {cfg.complexity_char_threshold} chars",
            )

        return RoutingDecision(
            selected_model=cfg.small_model,
            tier="small",
            reason="Short factual/deterministic prompt eligible for small model",
        )
