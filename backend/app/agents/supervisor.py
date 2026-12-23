"""Supervisor Agent orchestrating experiment lifecycle and delegation."""

from typing import Any, Callable, Coroutine
from uuid import UUID

from app.agents.base import AgentExecutionContext, BaseAgent
from app.core.config import Settings, get_settings
from app.core.logging import get_logger
from app.repositories.experiment_repo import ExperimentRepository

logger = get_logger(__name__)


class SupervisorAgent:
    """
    Coordinates experiment creation, execution context preparation, bounded delegation
    to one of the five specialised agents, failure capture, and run status completion.
    """

    def __init__(self, repo: ExperimentRepository, settings: Settings | None = None) -> None:
        self.repo = repo
        self.settings = settings or get_settings()

    async def dispatch(
        self,
        experiment_type: str,
        experiment_name: str,
        configuration: dict[str, Any],
        agent: BaseAgent[Any, Any],
        payload: Any,
        user_id: UUID | None = None,
    ) -> Any:
        experiment, run = await self.repo.create_experiment_and_run(
            experiment_type=experiment_type,
            name=experiment_name,
            configuration=configuration,
            user_id=user_id,
            status="running",
        )
        await self.repo.log_agent_event(
            run_id=run.id,
            agent_name="SupervisorAgent",
            event_type="delegated",
            metadata={"target_agent": agent.name, "experiment_type": experiment_type},
        )

        ctx = AgentExecutionContext(
            run_id=run.id,
            experiment_id=experiment.id,
            max_retries=self.settings.max_agent_retries,
            max_rounds=self.settings.max_agent_rounds,
            budget_limit_usd=self.settings.max_run_budget_usd,
        )

        try:
            result = await agent.run_with_retries(payload, ctx)
            await self.repo.update_run_status(run.id, "completed")
            await self.repo.log_agent_event(
                run_id=run.id,
                agent_name="SupervisorAgent",
                event_type="run_completed",
                metadata={"target_agent": agent.name},
            )
            return result
        except Exception as exc:
            await self.repo.update_run_status(run.id, "failed")
            await self.repo.log_agent_event(
                run_id=run.id,
                agent_name="SupervisorAgent",
                event_type="run_failed",
                metadata={"target_agent": agent.name, "error": str(exc)},
            )
            logger.error("supervisor_run_failed", run_id=str(run.id), error=str(exc))
            raise
