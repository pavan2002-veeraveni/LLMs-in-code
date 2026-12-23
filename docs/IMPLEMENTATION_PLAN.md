# Implementation Plan

## Phase Execution Roadmap

1. **Phase 1 — Repository Analysis (Completed/Current)**: Inspect workspace, document codebase analysis, existing components, gap analysis, system design, and implementation plan.
2. **Phase 2 — Architecture & Database**: Create `.env.example`, `requirements.txt`, `backend/app/core/*`, `backend/app/database/*`, 12 SQLAlchemy models matching the ERD, repository layer, and Alembic migrations.
3. **Phase 3 — Backend Core**: Implement `LLMService` (OpenAI SDK + configurable offline simulation/test double explicitly tagged as `provider_mode`), `ReportService`, `SupervisorAgent`, base agent contract with bounded retries, and FastAPI router/endpoints.
4. **Phase 4 — Five Assessment Modules & Agents**:
   - Module 1: `TokenService`, `TokenAgent`, `experiments/tokens.py` (20-prompt benchmark + Topic 3 cost recomputation).
   - Module 2: `ContextService`, `ContextAgent`, `experiments/context.py` (4x3 needle-in-a-haystack grid + sliding-window & map-reduce summarisation + document upload).
   - Module 3: `SamplingService`, `SamplingAgent`, `experiments/sampling.py` (6 configs x 20 runs = 120 executions + accuracy & diversity analysis).
   - Module 4: `ToolService`, `ToolCallingAgent`, `experiments/native_tools.py` (parallel `get_weather` + `fx` execution preserving `tool_call_id` + JSON traces).
   - Module 5: `CacheService`, `RoutingService`, `OptimisationAgent`, `experiments/router_cache.py` (exact-match cache, model router, 100-request workload, semantic cache stretch evaluation).
5. **Phase 5 — Frontend**: Scaffold Vite + React + TypeScript + Tailwind CSS + Recharts + Axios app with shared layout and all 9 pages (`Dashboard`, `TokenAccounting`, `ContextExperiments`, `SamplingStudy`, `ToolCalling`, `CostOptimisation`, `AgentMonitor`, `Reports`, `Settings`).
6. **Phase 6 — Integration**: Wire all frontend pages to `/api/v1` endpoints, verify persistence across PostgreSQL/SQLAlchemy and Redis/CacheService, and ensure empty/loading/error/running/success states.
7. **Phase 7 — Testing**: Write and execute comprehensive `pytest` backend unit + integration tests and `vitest` frontend tests. Fix all issues.
8. **Phase 8 — Reporting**: Execute reproducible experiments (and clearly distinguish live vs offline simulated mode), generate `traces/*.json`, `reports/*.csv`, `reports/final_assessment_report.md`, and remaining `docs/*.md`.
9. **Phase 9 — Deployment**: Create `backend/Dockerfile`, `frontend/Dockerfile`, `docker-compose.yml`, and verify service configs and health checks.
10. **Phase 10 — Final Validation**: Audit every acceptance criterion and write `README.md` including setup, results interpretation, limitations, and 300-word reflection.
