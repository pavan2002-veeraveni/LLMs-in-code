# System Design — Agentic LLM Engineering & Optimisation Platform

## 1. High-Level Architecture

The platform follows a decoupled client-server architecture with layered backend isolation:

```
Frontend (React + Vite + TS + Tailwind + Recharts)
        │  HTTP / JSON (Axios -> /api/v1/*)
        ▼
Backend API Layer (FastAPI Routers + Pydantic Schemas + Rate Limiting)
        │
        ▼
Agent Orchestration Layer (SupervisorAgent -> 5 Specialised Agents)
        │  Bounded Retry Loop & Execution Context
        ▼
Domain Services Layer (LLM, Token, Context, Sampling, Tool, Cache, Routing, Report)
        │
        ├──► Repositories Layer (SQLAlchemy Async/Sync Repositories) ──► PostgreSQL (12 Tables)
        ├──► Cache Layer (Redis + Exact/Semantic Keying) ──► Redis
        └──► LLM Provider Layer (OpenAI SDK / Configurable Provider + Deterministic Test Double)
```

## 2. Agent Execution Flow

1. User submits an experiment via Frontend UI or API (`POST /api/v1/{module}/run`).
2. API validates request with Pydantic, creates `Experiment` and `ExperimentRun` (`status="running"`), and delegates to `SupervisorAgent`.
3. `SupervisorAgent` selects the target specialised agent (`TokenAgent`, `ContextAgent`, `SamplingAgent`, `ToolCallingAgent`, `OptimisationAgent`), prepares bounded execution context (`max_retries`, `max_rounds`, `budget_limit_usd`), and logs `agent_started` in `agent_logs`.
4. Specialised agent executes LLM calls or local computation, collects observations, validates structured outputs, and retries bounded transient failures.
5. On completion, metrics are calculated, persisted into module-specific tables (`token_usage`, `context_results`, `sampling_results`, `tool_calls`, `tool_execution_traces`, `cache_metrics`, `model_usage`), run status updates to `"completed"`, and report/trace artifacts are generated on demand.

## 3. Security & Guardrails

- **No Secrets in Frontend**: All API keys remain strictly server-side via `backend/.env`.
- **Upload Safety**: Document upload validates extensions (`.txt`, `.md`, `.csv`, `.json`) and enforces configurable `MAX_UPLOAD_BYTES` (default 10 MB) using streaming chunk reads.
- **Spend & Loop Bounds**: `MAX_ROUNDS`, `MAX_RETRIES`, `MAX_RUN_BUDGET_USD`, and per-endpoint rate limits prevent runaway token expenditure.
- **Tool Allowlisting**: `ToolCallingAgent` executes only functions registered in the validated `ToolRegistry` with Pydantic argument verification.
