# Agentic LLM Engineering & Optimisation Platform — Complete Project Documentation

**Assessment**: Topic 6 — LLMs in Code  
**Repository**: https://github.com/pavan2002-veeraveni/LLMs-in-code  
**Live Production URL**: https://llms-in-code.vercel.app  
**Interactive API Docs**: https://llms-in-code.vercel.app/docs  
**CI Pipeline**: https://github.com/pavan2002-veeraveni/LLMs-in-code/actions/runs/51376443701 (`success`)  
**Date**: 2026-12-23  

---

## 1. Executive Summary

The **Agentic LLM Engineering & Optimisation Platform** is a production-oriented, full-stack web application built to measure, stress-test, and optimise five core LLM engineering capabilities required by the **Topic 6 — LLMs in Code** assessment:

1. **Token Accounting & Cost Estimation** (`tiktoken` pre-flight counting vs reported usage across 20 varied prompts).
2. **Context Window Management & Sliding-Window Summarisation** (`4 × 3` needle-in-a-haystack grid from `2,000` to `100,000` tokens with sliding-window & map-reduce recovery).
3. **Sampling Parameters & Determinism** (`temperature` × `top_p` sweep across `6 × 20 = 120` executions evaluating unique-output rate and objective accuracy).
4. **Native Function Calling with Parallel Tool Execution** (multi-tool dispatch via `asyncio.gather`, Pydantic argument validation, allowlisting, and exact `tool_call_id` correlation).
5. **Cost Optimisation through Caching & Model Routing** (`100`-request workload comparing uncached large-model baseline against exact-match caching, model routing, and semantic similarity caching).

Beyond the five modules, the platform includes a **Supervisor + 5-Agent orchestration engine**, an **18-table PostgreSQL schema** (12 core platform tables + 6 Authentication & RBAC tables), **JWT + rotating refresh-token Authentication**, **Role-Based Access Control (`admin`, `engineer`, `viewer`)**, **GitHub Actions CI**, **Docker Compose**, and a live **Vercel Services + Neon Postgres** production deployment.

> [!NOTE]
> **Measurement Honesty**: Because no `OPENAI_API_KEY` is configured in the local or deployed environment, all recorded benchmarks run under the explicitly labeled **`provider_mode="simulated"`** engine using real `tiktoken` (`o200k_base`) tokenization and realistic provider dynamics. No simulated output is ever reported as a live OpenAI API call. Switching to live OpenAI calls only requires adding `OPENAI_API_KEY` and setting `LLM_MODE=live`.

---

## 2. Planning & Phase Execution Roadmap

Initial inspection (`docs/CODEBASE_ANALYSIS.md`, `docs/EXISTING_COMPONENTS.md`, `docs/IMPLEMENTATION_GAP_ANALYSIS.md`) confirmed a greenfield repository containing only `.vscode/settings.json`. The project was planned and executed sequentially across 10 engineering phases plus RBAC, CI/CD, and cloud deployment phases:

| Phase | Scope | Outcome |
|---|---|---|
| **Phase 1 — Repository Analysis** | Inspect workspace, runtimes, starter specs, and constraints | Produced `CODEBASE_ANALYSIS.md`, `EXISTING_COMPONENTS.md`, `IMPLEMENTATION_GAP_ANALYSIS.md`, `SYSTEM_DESIGN.md`, `IMPLEMENTATION_PLAN.md` |
| **Phase 2 — Architecture & Database** | Separate `backend/` & `frontend/`, SQLAlchemy ORM, Alembic migrations | Authored 12 core ERD tables + `001_initial_schema.py` + `ExperimentRepository` |
| **Phase 3 — Backend Core** | Config, structured logging, security, exceptions, LLM & report services | Implemented FastAPI core, `LLMService`, `CacheService`, `RoutingService`, `ReportService`, `SupervisorAgent` |
| **Phase 4 — Five Assessment Modules** | Build 5 specialised agents and standalone CLI scripts | Implemented `tokens.py`, `context.py`, `sampling.py`, `native_tools.py`, `router_cache.py` + corresponding agents & services |
| **Phase 5 — Frontend Dashboard** | React 18 + Vite + TypeScript + Tailwind + Recharts + Axios | Built all 9 core pages + shared shell, badges, loading/empty/error/success states |
| **Phase 6 — Integration** | Connect frontend pages to real `/api/v1` endpoints + DB seeding | Built `seed_experiments.py`, wired Axios services, verified end-to-end persistence |
| **Phase 7 — Testing** | Pytest unit/integration + Vitest component tests | Verified backend (`pytest`) and frontend (`vitest` + `tsc && vite build`) |
| **Phase 8 — Reporting** | Generate structured JSON traces, CSV tables, and assessment report | Created `traces/*.json`, `reports/*.csv`, `reports/final_assessment_report.md` |
| **Phase 9 — Containerization** | `Dockerfile`s, `nginx.conf`, `docker-compose.yml` | Authored multi-service compose stack validated in GitHub Actions |
| **Phase 10 — Auth/RBAC, CI/CD & Deploy** | Full RBAC system, quality audit, GitHub Actions CI, Vercel + Neon Postgres | 18-table DB, JWT + rotating refresh tokens, Admin RBAC console, CI green (`51376443701`), live at `llms-in-code.vercel.app` |

---

## 3. Repository Structure & Technology Stack

### Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 18.3.1, TypeScript 5.7.2, Vite 6.0.6, Tailwind CSS 3.4.17, Recharts 2.15.0, Axios 1.7.9, Lucide React 0.469.0, Vitest 2.1.8 |
| **Backend** | Python 3.13, FastAPI 0.165.0, Pydantic 2.14.4, SQLAlchemy 2.1.9 (async), Alembic 1.15.2, OpenAI SDK 2.54.0, tiktoken 0.12.0, PyJWT 2.15.1, Redis 8.2.0, structlog 26.1.0, Pytest 9.2.0 |
| **Database & Cache** | PostgreSQL 16 (Neon Serverless in prod; SQLite `aiosqlite` in isolated tests), Redis 7 (with automatic in-memory fallback when absent) |
| **CI/CD & Hosting** | GitHub Actions (`.github/workflows/ci.yml`), Docker Compose (`docker-compose.yml`), Vercel Services Beta (`vercel.json`) |

### Directory Layout

```text
LLMs-in-code/
├── .github/workflows/ci.yml       # Backend + Frontend + Docker Compose CI
├── backend/
│   ├── alembic/versions/
│   │   ├── 001_initial_schema.py  # 12 core platform tables
│   │   └── 002_rbac_auth.py       # 6 Auth & RBAC tables + user extensions
│   ├── app/
│   │   ├── main.py                # FastAPI entrypoint, CORS, middleware, lifespan
│   │   ├── core/                  # config.py, security.py, logging.py, exceptions.py
│   │   ├── api/v1/endpoints/      # auth, admin, dashboard, tokens, context, sampling, tools, optimisation, agents, reports
│   │   ├── agents/                # base.py, supervisor.py, 5 specialised agents
│   │   ├── services/              # llm, token, context, sampling, tool, cache, routing, rbac, report
│   │   ├── models/                # 18 SQLAlchemy ORM entities
│   │   ├── schemas/               # Pydantic v2 request/response contracts
│   │   ├── repositories/          # ExperimentRepository
│   │   ├── database/              # Async engine, NullPool (Vercel), Neon SSL normalization
│   │   └── utils/                 # Model pricing & tiktoken/subword fallback encoding
│   ├── experiments/               # Standalone CLI scripts (tokens, context, sampling, native_tools, router_cache)
│   ├── scripts/                   # seed_experiments.py, seed_users.py
│   ├── tests/                     # 21 Pytest tests (unit, integration, RBAC, security/edge cases)
│   ├── Dockerfile
│   ├── pytest.ini
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── app/                   # App.tsx, router.tsx, providers.tsx
│   │   ├── components/            # AppShell, ProtectedRoute, StatusStates
│   │   ├── context/AuthContext.tsx
│   │   ├── pages/                 # Dashboard, TokenAccounting, ContextExperiments, SamplingStudy,
│   │   │                          # ToolCalling, CostOptimisation, AgentMonitor, Reports,
│   │   │                          # Settings, Login, Register, AccessControl
│   │   ├── services/              # api.ts (JWT + refresh), auth, experiment, agent
│   │   └── __tests__/App.test.tsx # 6 Vitest component/RBAC tests
│   ├── Dockerfile
│   ├── nginx.conf
│   └── package.json
├── docs/                          # Architecture, DB, API, Agent, Test & Complete docs
├── reports/                       # CSV comparison tables & final_assessment_report.md
├── traces/                        # Structured JSON execution traces
├── docker-compose.yml
├── vercel.json
├── .env.example
└── README.md
```

---

## 4. System Design & Architecture

### High-Level Layered Architecture

```mermaid
flowchart TD
    U["Browser Client (React + Vite + Recharts)"] -->|"HTTPS /api/v1 + Bearer JWT"| R["Vercel Services / Nginx / Vite Proxy"]
    R -->|"/(.*)"| FE["Static Vite SPA"]
    R -->|"/api/(.*)"| API["FastAPI API Layer (Pydantic v2 + Rate Limit + RBAC)"]
    API --> SUP["SupervisorAgent (Bounded Retries & Budget Caps)"]
    SUP --> A1["TokenAgent"]
    SUP --> A2["ContextAgent"]
    SUP --> A3["SamplingAgent"]
    SUP --> A4["ToolCallingAgent"]
    SUP --> A5["OptimisationAgent"]
    A1 --> SVC["Domain Services Layer"]
    A2 --> SVC
    A3 --> SVC
    A4 --> SVC
    A5 --> SVC
    SVC --> LLM["LLMService (OpenAI SDK / Simulated Mode)"]
    SVC --> CACHE["CacheService (Redis / In-Memory Fallback)"]
    SVC --> REPO["ExperimentRepository (SQLAlchemy Async)"]
    REPO --> DB["PostgreSQL 16 (Neon) / SQLite (Tests)"]
```

### Parallel Native Tool Calling Sequence (Module 4)

```mermaid
sequenceDiagram
    actor User
    participant Agent as ToolCallingAgent
    participant LLM as LLMService
    participant W as get_weather (mock)
    participant FX as fx (mock)
    User->>Agent: "Weather in Chennai and 250 USD in INR?"
    Agent->>LLM: Request with allowlisted JSON tool schemas
    LLM-->>Agent: 1 assistant message with 2 tool_calls + unique IDs
    par Concurrent Execution (asyncio.gather)
        Agent->>W: get_weather(city="Chennai")
        W-->>Agent: {city: "Chennai", c: 31, cond: "partly cloudy"}
    and
        Agent->>FX: fx(amount=250, frm="USD", to="INR")
        FX-->>Agent: {result: 20800.0, rate: 83.2}
    end
    Agent->>LLM: Both tool messages with original tool_call_id
    LLM-->>Agent: Combined final response
    Agent-->>User: Final answer + structured JSON trace
```

### Agent Execution Guardrails

- **Bounded Loops**: `MAX_AGENT_ROUNDS=5`, `MAX_AGENT_RETRIES=2` per `AgentExecutionContext`.
- **Pre-Flight Spend Cap**: `MAX_RUN_BUDGET_USD=5.00` validated before sending LLM requests.
- **Rate Limiting**: Per-client sliding-window limiter (`RATE_LIMIT_REQUESTS_PER_MINUTE=60`) on expensive `/run` endpoints.
- **Upload Safety**: Extension allowlist (`.txt`, `.md`, `.csv`, `.json`), UTF-8 check, streaming chunk reads capped at `MAX_UPLOAD_BYTES=10 MB`, strict JSON validation on grid parameters.
- **Tool Allowlisting**: `ToolRegistry` rejects unregistered tool names and validates arguments through Pydantic schemas before execution.

---

## 5. Database Design (18-Table Schema)

The database combines **12 core experiment/telemetry tables** (`001_initial_schema.py`) and **6 Authentication & RBAC tables** (`002_rbac_auth.py`), using UUID v4 primary keys, timezone-aware UTC timestamps, indexed foreign keys, and portable `JSONBType` (`JSONB` on PostgreSQL, `JSON` on SQLite).

```mermaid
erDiagram
    USERS ||--o{ EXPERIMENTS : creates
    USERS ||--o{ USER_ROLES : assigned
    ROLES ||--o{ USER_ROLES : grants
    ROLES ||--o{ ROLE_PERMISSIONS : contains
    PERMISSIONS ||--o{ ROLE_PERMISSIONS : mapped
    USERS ||--o{ REFRESH_TOKENS : holds
    USERS ||--o{ AUDIT_LOGS : triggers
    EXPERIMENTS ||--o{ EXPERIMENT_RUNS : contains
    EXPERIMENTS ||--o{ REPORTS : produces
    EXPERIMENT_RUNS ||--o{ TOKEN_USAGE : records
    EXPERIMENT_RUNS ||--o{ CONTEXT_RESULTS : records
    EXPERIMENT_RUNS ||--o{ SAMPLING_RESULTS : records
    EXPERIMENT_RUNS ||--o{ TOOL_CALLS : generates
    TOOL_CALLS ||--o{ TOOL_EXECUTION_TRACES : logs
    EXPERIMENT_RUNS ||--o{ CACHE_METRICS : measures
    EXPERIMENT_RUNS ||--o{ MODEL_USAGE : tracks
    EXPERIMENT_RUNS ||--o{ AGENT_LOGS : emits
```

### Serverless Report Durability

Because Vercel's serverless filesystem (`/tmp`) is ephemeral across cold starts, `GET /api/v1/reports/{report_id}/download` ([reports.py](file:///c:/Users/chinn/Downloads/LLMs%20in%20code/backend/app/api/v1/endpoints/reports.py)) first checks disk (enforcing `_resolve_safe_artifact_path` to block path traversal with HTTP `403`), and if missing, **reconstructs the exact CSV/JSON artifact directly from PostgreSQL**. Verified `8/8` reports returned HTTP `200` on a fresh cold-started Vercel container.

---

## 6. Authentication, Authorization & Security (RBAC)

- **Password Hashing**: PBKDF2-HMAC-SHA256 with random 16-byte salt and `120,000` iterations (`hmac.compare_digest` verification).
- **Token Architecture**:
  - **Access Token**: HS256 JWT (`30 min` TTL) carrying `sub`, `email`, `roles`, `permissions`, and `type="access"`.
  - **Refresh Token**: Cryptographically random opaque token (`7 days` TTL), stored SHA-256 hashed in `refresh_tokens`, rotated on every `/auth/refresh` (immediate revocation of old token), and bulk-revoked on logout, deactivation, or password change.
- **Self-Registration Safety**: `POST /api/v1/auth/register` always assigns the least-privilege `viewer` role.
- **Admin Safeguards**: Admins cannot remove their own `admin` role or deactivate their own account.
- **Audit Logging**: Every login, registration, logout, password change, role update, status change, and denied `403` access attempt is persisted to `audit_logs`.
- **Frontend Protection**: Axios injects `Authorization: Bearer` headers, performs single-flight `401` refresh-token rotation, filters navigation links by permission, gates routes with `<ProtectedRoute>`, disables run/cancel actions when lacking permission, and downloads reports via authenticated Blob requests.

### Role-Permission Matrix

| Permission | `admin` | `engineer` | `viewer` |
|---|:---:|:---:|:---:|
| `dashboard:read` | ✓ | ✓ | ✓ |
| `experiments:read` | ✓ | ✓ | ✓ |
| `experiments:run` | ✓ | ✓ | — |
| `agents:monitor` | ✓ | ✓ | ✓ |
| `agents:cancel` | ✓ | ✓ | — |
| `reports:read` | ✓ | ✓ | ✓ |
| `reports:download` | ✓ | ✓ | ✓ |
| `settings:read` | ✓ | ✓ | ✓ |
| `settings:write` | ✓ | — | — |
| `users:manage` | ✓ | — | — |
| `audit:read` | ✓ | — | — |

---

## 7. Implementation Summary

### Five Assessment Modules

| Module | Backend Files | Frontend Page | Key Capabilities |
|---|---|---|---|
| **1. Token Accounting** | `experiments/tokens.py`, `token_agent.py`, `token_service.py`, `endpoints/tokens.py` | [TokenAccounting.tsx](file:///c:/Users/chinn/Downloads/LLMs%20in%20code/frontend/src/pages/TokenAccounting.tsx) | Model-aware `tiktoken` counting + framing, pre-flight USD estimator, 20-prompt error benchmark, Topic 3 cost recomputation from DB `sampling_results`, Predicted vs Actual & Error % charts |
| **2. Context Window** | `experiments/context.py`, `context_agent.py`, `context_service.py`, `endpoints/context.py` | [ContextExperiments.tsx](file:///c:/Users/chinn/Downloads/LLMs%20in%20code/frontend/src/pages/ContextExperiments.tsx) | Token-exact haystack generator (handles BPE cross-boundary merges), `4×3` grid (`2k–100k` × `5%/50%/95%`), truncation & lost-in-the-middle detection, sliding-window & map-reduce summarisation, validated multipart upload |
| **3. Sampling & Determinism** | `experiments/sampling.py`, `sampling_agent.py`, `sampling_service.py`, `endpoints/sampling.py` | [SamplingStudy.tsx](file:///c:/Users/chinn/Downloads/LLMs%20in%20code/frontend/src/pages/SamplingStudy.tsx) | `3 × 2` config sweep (`T=0.0/0.7/1.2`, `top_p=1.0/0.3`) × `20` reps = `120` executions, unique-output rate, modal share, objective accuracy, token/latency tracking, evidence-based recommendation |
| **4. Native Tool Calling** | `experiments/native_tools.py`, `tool_calling_agent.py`, `tool_service.py`, `endpoints/tools.py` | [ToolCalling.tsx](file:///c:/Users/chinn/Downloads/LLMs%20in%20code/frontend/src/pages/ToolCalling.tsx) | Provider-native tool schemas, allowlisted `ToolRegistry` (`get_weather`, `fx` mock providers), concurrent `asyncio.gather` execution, verbatim `tool_call_id` correlation, structured JSON trace, native vs hand-parsed JSON comparison |
| **5. Cost Optimisation** | `experiments/router_cache.py`, `optimisation_agent.py`, `cache_service.py`, `routing_service.py`, `endpoints/optimisation.py` | [CostOptimisation.tsx](file:///c:/Users/chinn/Downloads/LLMs%20in%20code/frontend/src/pages/CostOptimisation.tsx) | Canonical SHA-256 exact cache key (model + messages + params + tools + config), Redis + local fallback, configurable small/large model router, 100-request benchmark, semantic similarity cache with false-hit rate measurement |

### Additional Platform Pages

- **Dashboard** (`/`): Live database-backed KPI cards, run status bar chart, recent experiment runs table.
- **Agent Monitor** (`/agents`): Supervisor/agent telemetry, durations, retries, error details, interactive execution log viewer, and `Cancel` action for active runs.
- **Reports** (`/reports`): Catalog and authenticated durable download of CSV/JSON artifacts.
- **Settings** (`/settings`): Read-only masked runtime config, guardrails, DB/Redis health, and authenticated **Change Password** form.
- **Access Control** (`/access-control`, `admin` only): User provisioning, live role toggles, account activate/deactivate, role-permission matrix, and security audit log viewer.
- **Login & Register** (`/login`, `/register`): JWT authentication screens with one-click demo credential autofill on the deployed login page.

---

## 8. Execution & Operations Guide

### Local Development

```bash
# 1. Backend
cd backend
pip install -r requirements.txt
cp ../.env.example ../.env
python scripts/seed_users.py          # Seeds admin, engineer, viewer accounts
python scripts/seed_experiments.py    # Seeds all 5 assessment runs
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

# 2. Frontend (separate terminal)
cd frontend
npm install
npm run dev                           # http://localhost:5173
```

### Running Standalone Assessment Scripts

```bash
cd backend
python -m experiments.tokens
python -m experiments.context
python -m experiments.sampling
python -m experiments.native_tools
python -m experiments.router_cache
```

### Running Tests & Builds

```bash
cd backend && pytest -v               # 21 backend tests
cd frontend && npm test && npm run build
```

### Docker Compose Deployment

```bash
cp .env.example .env
docker compose up --build
# Frontend: http://localhost:3000 | Backend API Docs: http://localhost:8000/docs
```

### GitHub Actions CI (`.github/workflows/ci.yml`)

Triggered automatically on every push/PR to `main`/`master`:
1. **`Backend (Pytest + Alembic + Compile)`**: Spins up PostgreSQL 16 + Redis 7 services, runs `compileall`, `alembic upgrade head`, and `pytest -v`.
2. **`Frontend (Vitest + TypeScript + Vite Build)`**: Runs `npm ci`, `npm test`, and `npm run build` on Node.js 22.
3. **`Docker Compose Validation`**: Runs `docker compose config -q` and `docker compose build backend frontend`.

---

## 9. Testing Strategy & Verified Results

| Suite | Command | Result | Coverage Highlights |
|---|---|---|---|
| **Backend Pytest** | `cd backend && pytest -v` | **`21 passed, 0 failed`** | Token math & `<=2%` error, USD precision, BPE-safe haystack sizing & 100k sliding-window recovery, sampling determinism, tool allowlist/validation, parallel `tool_call_id` mapping, cache key uniqueness, routing policy, DB persistence, Auth/RBAC (`401`, `403`, rotation, revocation, password change, audit logs), path-traversal guard, upload validation, durable DB report reconstruction, semantic cache false-hit sensitivity |
| **Frontend Vitest** | `cd frontend && npm test` | **`6 passed, 0 failed`** | Unauthenticated redirect to `/login`, authenticated Dashboard metrics & chart, viewer RBAC sidebar filtering & disabled run buttons, admin Token Accounting & Access Control console, API error banner, Settings password mismatch validation |
| **Frontend Build** | `cd frontend && npm run build` | **`PASSED` (exit 0)** | `tsc` strict type-check + Vite production bundle (`2076` modules) |
| **GitHub Actions CI** | Run `51376443701` (`9aa0116`) | **`success`** | All 3 jobs passed (including real PostgreSQL 16 Alembic migrations and Docker builds) |
| **Live Production Smoke** | `https://llms-in-code.vercel.app` | **`PASSED`** | Frontend `200`, `/login` deep link `200`, Neon Postgres `connected`, `401`/`403` RBAC checks, `5/5` seeded experiments, `8/8` durable report downloads, `0` runtime errors |

---

## 10. Experiment Results & Analysis (`provider_mode="simulated"`)

### Local Baseline Artifacts (`reports/` & `traces/`)

| Module | Key Measured Result | Acceptance Target | Status |
|---|---|---|---|
| **1. Token Accounting** | 20 varied prompts, **`1.48%` mean error**, **`$0.000632`** spend; Topic 3 recomputed cost: **`$0.003927`** (`120` executions) | Mean error `<= 2.0%` | Met |
| **2. Context Window** | `4×3` grid (`2k–100k` × `5%/50%/95%`); baseline **`66.7%`** (`8/12`) due to truncation & middle recall loss at `32k–100k`; **Sliding-Window & Map-Reduce = `100%` at `100k`** | 12 configs, `>90%` at max size | Met |
| **3. Sampling & Determinism** | `T=0.0, top_p=1.0`: **`1/20` unique (`100%` modal, `100%` acc)** vs `T=1.2, top_p=1.0`: **`8/20` unique (`20%` modal, `85%` acc)** | 6 configs × 20 runs (`120` total) | Met |
| **4. Native Tool Calling** | Round 1 emitted 2 parallel calls: `get_weather` (`call_04a4f61be85d`) & `fx` (`call_6de506c012e2`); returned `31°C, partly cloudy` & `20800.0 INR` (mock providers) | Parallel multi-tool + exact `tool_call_id` | Met |
| **5. Cost Optimisation** | `100`-req workload: **`78` hits / `22` misses (`78.0%`)**, **`$0.028480 → $0.002101` (`92.62%` saved)**, accuracy **`100% → 100%`**, **`0`** semantic false hits @ `0.92` | 100 reqs, savings + accuracy | Met |

### Live Vercel + Neon Postgres Production Results (Real `tiktoken` `o200k_base`)

- **SamplingAgent**: `120` executions persisted
- **TokenAgent**: **`0.08%`** mean error | Topic 3 recomputed cost: **`$0.0025836`**
- **ContextAgent**: baseline **`77.8%`** (`2k, 8k, 32k` × `5%/50%/95%`) | sliding-window @ max size **`100%`**
- **ToolCallingAgent**: parallel batch **`True`**, `2` calls correlated cleanly
- **OptimisationAgent**: **`78.0%`** cache hit rate | **`93.31%`** cost savings
- **Live Dashboard Totals**: `5` completed, `0` failed, `205,762` tokens, `$0.03347` spend, `$0.019044` savings, `531.34 ms` avg duration

---

## 11. Deployment Summary & Live Demo Credentials

- **Production URL**: https://llms-in-code.vercel.app
- **API Docs**: https://llms-in-code.vercel.app/docs
- **Hosting Model**: Vercel Services *(Beta)* (`frontend`: Vite SPA + `backend`: FastAPI Python Function `maxDuration: 60`)
- **Database**: Neon Postgres Free tier (`llms-in-code-db`, `iad1`), SSL-enabled with `NullPool` on serverless
- **Live Demo Accounts** (displayed on `/login` with one-click **Use** autofill):
  - **Admin**: `admin@platform.local` / `Adm-eb_XjFt8wlxmogRA!`
  - **Engineer**: `engineer@platform.local` / `EngineerPass123!`
  - **Viewer**: `viewer@platform.local` / `ViewerPass123!`

> [!WARNING]
> Because demo credentials are intentionally shown on the public login page for assessment review, rotate passwords or remove the public demo panel before connecting a production `OPENAI_API_KEY` or storing sensitive user data.

---

## 12. Limitations & Future Enhancements

1. **Live OpenAI Execution**: `OPENAI_API_KEY` is not yet configured in production; adding it and setting `LLM_MODE=live` switches all 5 modules to live OpenAI API traffic with zero code changes.
2. **Managed Redis Cache**: Production currently reports `redis: "fallback_in_memory"` because Upstash for Redis on Vercel Marketplace offers Pay As You Go (`$0.20 / 100K commands`) rather than a zero-cost tier. Attaching Upstash (or any external `REDIS_URL`) enables shared multi-instance Redis caching immediately.
3. **Async Background Job Queue**: Very long live `100k`-token or `120`-call sweeps can run synchronously up to `maxDuration: 60` on Vercel; moving them to a queue/worker (e.g., Celery/BullMQ/Vercel Queues) is the natural next scaling step.
4. **Live Provider Benchmarks**: Re-run `python -m experiments.*` once `OPENAI_API_KEY` is set to compare real OpenAI API latency, BPE boundary drift, and `temperature=0` non-determinism against the simulated baseline.

---

## 13. Assessment Reflection

Building this Topic 6 platform end-to-end demonstrated why empirical measurement matters far more than intuition when integrating LLMs into production software. In Module 1, replacing naive character-ratio heuristics with `tiktoken` (`o200k_base`) plus per-message chat framing (`+3` per message and `+3` reply priming) kept pre-flight input estimation error well under the `2%` threshold (`1.48%` offline, `0.08%` on live `o200k_base` deployment) while reinforcing that output spend can only be reconciled post-call from provider-reported `completion_tokens`. In Module 2, building token-exact haystacks exposed how easily naive single-shot prompting drops facts when documents exceed context limits or place critical information mid-context — and also surfaced a real BPE cross-boundary merge quirk resolved by re-encoding after stitching. Sliding-window chunking with overlap and map-reduce extraction completely eliminated truncation and held `100%` recall at `100,000` tokens. In Module 3, sweeping `temperature` and `top_p` across `120` executions quantified the diversity-vs-reliability trade-off: `T=0.0, top_p=1.0` produced `1/20` unique outputs with `100%` objective accuracy, whereas `T=1.2, top_p=1.0` expanded diversity to `8/20` but degraded arithmetic accuracy to `85%`, justifying `temperature=0.0` paired with strict schema validation (without overclaiming bit-level determinism) for agent decision loops. In Module 4, provider-native function calling enabled concurrent execution of `get_weather` and `fx` via `asyncio.gather` while preserving exact `tool_call_id` correlation, dramatically reducing failure modes compared to brittle hand-parsed JSON. Finally, Module 5 proved that cost optimisation must always be measured alongside accuracy: keying exact caches on model name, messages, and parameters prevented cross-model staleness, while strict semantic similarity thresholds (`0.92`) avoided false hits across near-duplicate queries (`0` false hits vs false hits at `0.40`), cutting workload spend by over `92%` without losing accuracy. Pairing these modules with RBAC, audit logging, automated CI, durable DB-backed reports, and cloud deployment transformed the assessment into a genuinely production-minded engineering platform.
