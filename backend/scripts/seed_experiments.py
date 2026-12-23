"""Seed script: executes all 5 Topic 6 assessment agents through SupervisorAgent and persists results."""

import asyncio
from pathlib import Path
import sys

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.agents.context_agent import ContextAgent
from app.agents.optimisation_agent import OptimisationAgent
from app.agents.sampling_agent import SamplingAgent
from app.agents.supervisor import SupervisorAgent
from app.agents.token_agent import TokenAgent
from app.agents.tool_calling_agent import ToolCallingAgent
from app.core.config import get_settings
from app.database.connection import get_session_factory, init_db
from app.repositories.experiment_repo import ExperimentRepository
from app.schemas.context import ContextRunRequest
from app.schemas.optimisation import OptimisationRunRequest
from app.schemas.sampling import SamplingRunRequest
from app.schemas.tokens import TokenRunRequest
from app.schemas.tools import ToolRunRequest
from app.services.cache_service import CacheService
from app.services.llm_service import LLMService
from app.services.report_service import ReportService


async def main() -> None:
    settings = get_settings()
    await init_db(settings)

    llm_service = LLMService(settings)
    cache_service = CacheService(settings)
    report_service = ReportService(settings)
    session_factory = get_session_factory(settings)

    async with session_factory() as session:
        repo = ExperimentRepository(session)
        supervisor = SupervisorAgent(repo, settings)

        # Check if already seeded
        agg = await repo.get_dashboard_aggregates()
        if agg["total_experiments"] >= 5:
            print(f"Database already seeded with {agg['total_experiments']} experiment runs. Skipping.")
            return

        print(f"Seeding database in provider_mode='{llm_service.provider_mode}'...")

        # 1. Run Sampling first so TokenAgent can recompute Topic 3 cost from real DB rows
        sampling_req = SamplingRunRequest()
        sampling_res = await supervisor.dispatch(
            experiment_type="sampling_determinism",
            experiment_name=sampling_req.name,
            configuration=sampling_req.model_dump(mode="json"),
            agent=SamplingAgent(repo, llm_service, report_service),
            payload=sampling_req,
        )
        print(f"  [1/5] SamplingAgent completed: run_id={sampling_res.run_id}, executions={sampling_res.total_executions}")

        # 2. Token Accounting (recomputes Topic 3 benchmark cost from SamplingResult)
        token_req = TokenRunRequest()
        token_res = await supervisor.dispatch(
            experiment_type="token_accounting",
            experiment_name=token_req.name,
            configuration=token_req.model_dump(mode="json"),
            agent=TokenAgent(repo, llm_service, report_service),
            payload=token_req,
        )
        topic3_cost = token_res.topic3_recomputed.recomputed_cost_usd if token_res.topic3_recomputed else 0.0
        print(
            f"  [2/5] TokenAgent completed: run_id={token_res.run_id}, mean_err={token_res.mean_error_pct}%, "
            f"topic3_recomputed=${topic3_cost:.6f}"
        )

        # 3. Context Window 4x3 Grid + Sliding-Window + Map-Reduce
        context_req = ContextRunRequest()
        context_res = await supervisor.dispatch(
            experiment_type="context_window",
            experiment_name=context_req.name,
            configuration=context_req.model_dump(mode="json", exclude={"document_text"}),
            agent=ContextAgent(repo, llm_service, report_service),
            payload=context_req,
        )
        print(
            f"  [3/5] ContextAgent completed: run_id={context_res.run_id}, "
            f"baseline={context_res.baseline_overall_accuracy:.0%}, "
            f"sliding@100k={context_res.sliding_window_accuracy_at_max:.0%}"
        )

        # 4. Native Parallel Tool Calling
        tool_req = ToolRunRequest()
        tool_res = await supervisor.dispatch(
            experiment_type="native_tool_calling",
            experiment_name=tool_req.name,
            configuration=tool_req.model_dump(mode="json"),
            agent=ToolCallingAgent(repo, llm_service, report_service),
            payload=tool_req,
        )
        print(
            f"  [4/5] ToolCallingAgent completed: run_id={tool_res.run_id}, "
            f"parallel={tool_res.parallel_batch_detected}, calls={len(tool_res.tool_calls)}"
        )

        # 5. Cost Optimisation (100-request workload)
        opt_req = OptimisationRunRequest()
        opt_res = await supervisor.dispatch(
            experiment_type="cost_optimisation",
            experiment_name=opt_req.name,
            configuration=opt_req.model_dump(mode="json"),
            agent=OptimisationAgent(repo, llm_service, cache_service, report_service),
            payload=opt_req,
        )
        print(
            f"  [5/5] OptimisationAgent completed: run_id={opt_res.run_id}, "
            f"hit_rate={opt_res.hit_rate_pct}%, savings={opt_res.savings_pct}%"
        )

        await session.commit()
        print("Seeding complete!")


if __name__ == "__main__":
    asyncio.run(main())
