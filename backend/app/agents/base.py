"""Base agent contract with bounded retries, structured logging, and error handling."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Generic, TypeVar
from uuid import UUID

from app.core.config import Settings, get_settings
from app.core.logging import get_logger
from app.repositories.experiment_repo import ExperimentRepository

TInput = TypeVar("TInput")
TOutput = TypeVar("TOutput")

logger = get_logger(__name__)


@dataclass
class AgentExecutionContext:
    run_id: UUID
    experiment_id: UUID
    max_retries: int = 2
    max_rounds: int = 5
    budget_limit_usd: float = 5.0


class BaseAgent(ABC, Generic[TInput, TOutput]):
    """Abstract specialised agent enforcing validation, bounded retries, and audit logs."""

    name: str = "base_agent"

    def __init__(self, repo: ExperimentRepository, settings: Settings | None = None) -> None:
        self.repo = repo
        self.settings = settings or get_settings()

    @abstractmethod
    def validate_input(self, payload: TInput) -> None:
        """Validate payload before any LLM call or spend occurs."""

    @abstractmethod
    async def execute(self, payload: TInput, ctx: AgentExecutionContext) -> TOutput:
        """Execute the domain task and persist structured metrics."""

    async def run_with_retries(self, payload: TInput, ctx: AgentExecutionContext) -> TOutput:
        self.validate_input(payload)
        await self.repo.log_agent_event(
            run_id=ctx.run_id,
            agent_name=self.name,
            event_type="agent_started",
            metadata={"max_retries": ctx.max_retries, "budget_limit_usd": ctx.budget_limit_usd},
        )

        last_error: Exception | None = None
        for attempt in range(ctx.max_retries + 1):
            try:
                result = await self.execute(payload, ctx)
                await self.repo.log_agent_event(
                    run_id=ctx.run_id,
                    agent_name=self.name,
                    event_type="agent_completed",
                    metadata={"attempt": attempt + 1},
                )
                return result
            except Exception as exc:
                last_error = exc
                logger.warning(
                    "agent_attempt_failed",
                    agent=self.name,
                    run_id=str(ctx.run_id),
                    attempt=attempt + 1,
                    error=str(exc),
                )
                await self.repo.log_agent_event(
                    run_id=ctx.run_id,
                    agent_name=self.name,
                    event_type="agent_retry" if attempt < ctx.max_retries else "agent_failed",
                    metadata={"attempt": attempt + 1, "error": str(exc)},
                )
                if attempt >= ctx.max_retries:
                    break

        assert last_error is not None
        raise last_error
