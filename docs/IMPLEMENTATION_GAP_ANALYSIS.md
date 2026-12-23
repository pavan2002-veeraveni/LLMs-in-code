# Implementation Gap Analysis

## 1. Platform Infrastructure Gaps

| Requirement | Current State | Gap & Remediation |
|---|---|---|
| Independent Backend | None | Build FastAPI service under `backend/` with clean separation: `api -> agents -> services -> repositories -> models`. |
| Independent Frontend | None | Build React + TypeScript + Vite + Tailwind + Recharts UI under `frontend/` communicating strictly via REST `/api/v1`. |
| PostgreSQL Persistence | None | Implement SQLAlchemy 2.0 models for all 12 ERD tables (`users`, `experiments`, `experiment_runs`, `token_usage`, `context_results`, `sampling_results`, `tool_calls`, `tool_execution_traces`, `cache_metrics`, `model_usage`, `agent_logs`, `reports`) and Alembic migrations. |
| Redis Integration | None | Implement `CacheService` supporting Redis connection with automatic in-process fallback for unit testing, plus hit/miss/cost tracking. |
| Security & Config | None | `.env.example`, Pydantic `BaseSettings`, file upload validation (extension & size limits), JWT auth, per-endpoint rate limiting, expenditure caps, and tool allowlisting. |

## 2. Five Assessment Module Gaps

| Module | Starter Capability | Missing Production & Assessment Requirements |
|---|---|---|
| **1. Token Accounting** | Basic `count()`, `estimate_usd()`, `call_and_compare()` | Model-aware `tiktoken` encoding + chat framing rules; 20 varied prompts evaluation; input & output cost breakdown; Topic 3 benchmark cost recomputation; DB persistence; `/api/v1/tokens/*` endpoints. |
| **2. Context Window** | `haystack()`, `probe()` with naive word repetition | Exact token-aware synthetic document generator; 4x3 grid (2k, 8k, 32k, 100k x 5%, 50%, 95%); truncation detection; lost-in-the-middle analysis; sliding-window & map-reduce summarisation (>90% accuracy at 100k); multipart file upload; DB persistence. |
| **3. Sampling & Determinism** | `sweep()` printing unique/modal counts | 6 configurations (temp `0.0, 0.7, 1.2` x top_p `1.0, 0.3`) x 20 repetitions = 120 runs; objective-answer accuracy evaluation; token & latency measurement; retained output storage; evidence-based recommendation without overclaiming `temp=0` determinism. |
| **4. Native Function Calling** | Sequential `for call in m.tool_calls:` loop | Parallel execution (`asyncio.gather`) for multi-tool calls; schema & Pydantic argument validation; tool allowlist registry; `tool_call_id` preservation; max execution rounds; structured JSON trace (`traces/native_tool_calling.json`); hand-parsed JSON vs native comparison. |
| **5. Cost Optimisation** | Sync `cache.json` + simple keyword router | Exact-match cache key including model, messages, temperature/top_p, tools, config; configurable routing policy (small vs large model); 100-request workload benchmark; actual spend & accuracy tracking; stretch goal semantic embedding cache with false-hit rate evaluation. |

## 3. UI & Reporting Gaps

- All 9 frontend pages (`Dashboard`, `TokenAccounting`, `ContextExperiments`, `SamplingStudy`, `ToolCalling`, `CostOptimisation`, `AgentMonitor`, `Reports`, `Settings`) need implementation with loading, empty, error, running, and success states.
- `traces/` JSON artifacts, `reports/` CSV summaries, and `reports/final_assessment_report.md` must be generated from verifiable code runs.
