# Agent Architecture

## Supervisor & Specialised Agents

The orchestration layer implements a strict **Supervisor -> Specialised Agent** delegation pattern with bounded retries and budget validation:

1. **`SupervisorAgent`** (`backend/app/agents/supervisor.py`):
   - Creates `Experiment` and `ExperimentRun` records (`status="running"`).
   - Builds `AgentExecutionContext` (`max_retries`, `max_rounds`, `budget_limit_usd`).
   - Delegates to the target specialised agent and updates run status (`completed` / `failed`) with structured `agent_logs`.
2. **`TokenAgent`** (`backend/app/agents/token_agent.py`): Evaluates predicted vs actual tokens, validates budget before running, recomputes Topic 3 costs from `sampling_results`, and exports CSV/JSON reports.
3. **`ContextAgent`** (`backend/app/agents/context_agent.py`): Generates token-aware haystacks, probes baseline 4x3 grid, executes sliding-window & map-reduce recovery, and records truncation.
4. **`SamplingAgent`** (`backend/app/agents/sampling_agent.py`): Sweeps `(temperature, top_p)` configurations across `N` repetitions for both output diversity and objective accuracy.
5. **`ToolCallingAgent`** (`backend/app/agents/tool_calling_agent.py`): Enforces tool allowlisting and Pydantic argument validation, dispatches independent `tool_calls` concurrently via `asyncio.gather`, preserves `tool_call_id`, and bounds rounds to `max_rounds`.
6. **`OptimisationAgent`** (`backend/app/agents/optimisation_agent.py`): Benchmarks uncached large-model baseline vs exact-match Redis/local cache + policy-based model routing + semantic similarity cache false-hit measurement.

## Guardrails

- **Bounded Loops**: `MAX_AGENT_ROUNDS` (default 5) and `MAX_AGENT_RETRIES` (default 2).
- **Pre-Flight Spend Cap**: `MAX_RUN_BUDGET_USD` checked during `validate_input()`.
- **Tool Allowlist**: `ToolRegistry` rejects any tool name not explicitly registered.
- **Rate Limiting**: Sliding-window per-client limiter on expensive `/run` endpoints.
