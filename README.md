# Agentic LLM Engineering & Optimisation Platform (Topic 6)

[![CI](https://github.com/pavan2002-veeraveni/LLMs-in-code/actions/workflows/ci.yml/badge.svg)](https://github.com/pavan2002-veeraveni/LLMs-in-code/actions/workflows/ci.yml)

**Live Production Deployment**: https://llms-in-code.vercel.app  
**Interactive API Docs**: https://llms-in-code.vercel.app/docs  
**Repository**: https://github.com/pavan2002-veeraveni/LLMs-in-code

## 1. Project Overview

A full-stack Agentic LLM Engineering Platform built for **Topic 6 — LLMs in Code**. The platform measures and optimises five core LLM engineering capabilities using a decoupled React dashboard, a FastAPI backend, a Supervisor + 5-Agent orchestration layer, PostgreSQL persistence (12-table ERD), and Redis caching:

1. **Token Accounting & Cost Estimation** (`tokens.py`, `TokenAgent`)
2. **Context Window Stress & Sliding-Window Summarisation** (`context.py`, `ContextAgent`)
3. **Sampling Parameters & Determinism** (`sampling.py`, `SamplingAgent`)
4. **Native Function Calling with Parallel Tool Execution** (`native_tools.py`, `ToolCallingAgent`)
5. **Cost Optimisation via Caching & Model Routing** (`router_cache.py`, `OptimisationAgent`)

## 2. Architecture

- **Frontend**: React 18, TypeScript, Vite, Tailwind CSS, Recharts, Axios (`frontend/`)
- **Backend**: FastAPI, Pydantic v2, SQLAlchemy 2 (async), Alembic, OpenAI SDK, `tiktoken`, `structlog` (`backend/`)
- **Database**: PostgreSQL 16 (12 tables with UUID PKs, JSONB configs/traces, UTC timestamps; SQLite `aiosqlite` supported for isolated tests)
- **Cache**: Redis 7 with automatic local fallback when Redis is unavailable in standalone dev/test runs
- **Agents**: `SupervisorAgent` -> `TokenAgent`, `ContextAgent`, `SamplingAgent`, `ToolCallingAgent`, `OptimisationAgent`

## 3. Technology Stack

- **Backend**: Python 3.13, FastAPI 0.165.0, SQLAlchemy 2.1.9, Pydantic 2.14.4, OpenAI 2.54.0, tiktoken 0.12.0, Redis 8.2.0, Pytest 9.2.0
- **Frontend**: Node.js 24, React 18.3.1, Vite 6.0.6, TypeScript 5.7.2, Tailwind CSS 3.4.17, Recharts 2.15.0, Axios 1.7.9, Vitest 2.1.8

## 4. Folder Structure

```text
├── backend/
│   ├── alembic/                  # Alembic migrations (001_initial_schema.py)
│   ├── app/
│   │   ├── agents/               # Supervisor + 5 specialised agents
│   │   ├── api/v1/endpoints/     # REST controllers
│   │   ├── core/                 # Config, security, logging, exceptions
│   │   ├── database/             # Async SQLAlchemy engine & base types
│   │   ├── models/               # 12-table ORM matching ERD
│   │   ├── repositories/         # Data access layer
│   │   ├── schemas/              # Pydantic request/response models
│   │   ├── services/             # LLM, token, context, sampling, tool, cache, routing, report
│   │   └── utils/                # Pricing & tokenizer utilities
│   ├── experiments/              # Standalone CLI scripts for Tasks 1-5
│   ├── tests/                    # Pytest unit & integration suite
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── app/                  # Router & providers
│   │   ├── components/           # Layout & status UI components
│   │   ├── pages/                # 9 engineering dashboard pages
│   │   ├── services/             # Axios API clients
│   │   └── __tests__/            # Vitest frontend test suite
│   ├── Dockerfile
│   └── package.json
├── docs/                         # Architecture, DB, API, Agent & Test docs
├── traces/                       # Structured JSON experiment traces
├── reports/                      # CSV outputs & final_assessment_report.md
├── docker-compose.yml
└── .env.example
```

## 5. Prerequisites

- Python 3.11+ (tested on 3.13.15)
- Node.js 20+ and npm (tested on v24.13.0 / npm 11.6.2)
- PostgreSQL 16 & Redis 7 (or Docker Compose)
- Optional: `OPENAI_API_KEY` for live OpenAI API calls (without a key, `LLM_MODE=auto` runs in explicit `simulated` mode and labels all responses accordingly)

## 6. Installation

```bash
# Backend
cd backend
pip install -r requirements.txt

# Frontend
cd ../frontend
npm install
```

## 7. Environment Setup

```bash
cp .env.example .env
# Edit .env with DATABASE_URL, REDIS_URL, and OPENAI_API_KEY (leave blank for offline simulated mode)
```

## 8. Database Setup

```bash
cd backend
alembic upgrade head
```

## 9. Redis Setup

Start Redis locally on port `6379` or via Docker (`docker compose up -d redis`). If Redis is absent in dev, `CacheService` logs fallback status and maintains exact/semantic caching in memory.

## 10. Frontend Execution

```bash
cd frontend
npm run dev
# Opens on http://localhost:5173 (proxying /api to http://localhost:8000)
```

## 11. Backend Execution

```bash
cd backend
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

## 12. Running Individual Experiments

```bash
cd backend
python -m experiments.tokens
python -m experiments.context
python -m experiments.sampling
python -m experiments.native_tools
python -m experiments.router_cache
```

## 13. Running Tests

```bash
# Backend unit, integration, RBAC & security tests (20 tests)
cd backend && pytest -v

# Frontend unit/component tests (6 tests) & production build
cd frontend && npm test && npm run build
```

## 13b. Authentication & Role-Based Access Control (RBAC)

`REQUIRE_AUTH=true` is enabled by default. The platform enforces JWT Bearer access tokens (`30 min` expiry), SHA-256 hashed rotating opaque refresh tokens (`7 days`), and fine-grained RBAC permissions stored in PostgreSQL/SQLite (`roles`, `permissions`, `role_permissions`, `user_roles`, `refresh_tokens`, `audit_logs`):

- **`admin`**: Full platform control (`users:manage`, `audit:read`, `settings:write`, all experiments/agents/reports).
- **`engineer`**: Read/run experiments, monitor/cancel agents, read/download reports, read settings.
- **`viewer`**: Read-only dashboards, experiment results, agent monitor, reports, and settings (default role on self-registration).

Seed local accounts with:

```bash
cd backend
python scripts/seed_users.py
```

Default local credentials (override with `SEED_*` env vars):
- `admin@platform.local` / `AdminPass123!`
- `engineer@platform.local` / `EngineerPass123!`
- `viewer@platform.local` / `ViewerPass123!`

## 14. Docker Deployment

```bash
cp .env.example .env
docker compose up --build
# Frontend: http://localhost:3000 | Backend API Docs: http://localhost:8000/docs
```

## 15. Results Interpretation

All offline baseline experiments ran cleanly under `provider_mode="simulated"` (see `reports/final_assessment_report.md`):
- **Token Accounting**: 20 varied prompts achieved **1.48% mean error** (within the 2% target) and **\$0.000632** total spend.
- **Context Window**: Baseline dropped from **100%** accuracy at 2k–8k tokens to **33.3%** at 32k–100k tokens due to truncation and lost-in-the-middle degradation; **sliding-window** and **map-reduce** maintained **100% accuracy** at 100k tokens.
- **Sampling**: `T=0.0, top_p=1.0` produced `1/20` unique outputs (`100%` modal share, `100%` accuracy) while `T=1.2, top_p=1.0` increased unique outputs to `8/20` (`20%` modal share) and lowered accuracy to `85%`.
- **Native Tool Calling**: Round 1 emitted 2 parallel calls (`get_weather`, `fx`) executed concurrently and correlated via exact `tool_call_id`s.
- **Cost Optimisation**: Across 100 requests, exact+semantic caching (`78%` hit rate) plus model routing reduced cost by **92.62%** (`$0.028480` to `$0.002101`) with **100%** accuracy preserved and `0` semantic false hits.

## 16. Limitations

- Live OpenAI API smoke runs were not executed in this workspace because `OPENAI_API_KEY` is unset and sandbox network access is restricted; all metrics collected locally are explicitly tagged `provider_mode="simulated"`.
- Docker daemon is not installed in the local Windows host, so `Dockerfile`s and `docker-compose.yml` were authored and reviewed statically rather than container-booted locally.
- In airgapped sandboxes where `tiktoken` cannot download `o200k_base.tiktoken`, `get_encoding_for_model` uses an offline lossless subword fallback instead of failing.

## 17. Assessment Reflection

Building this Topic 6 platform reinforced why disciplined engineering measurement matters far more than intuition when putting LLMs into production code. In Module 1, replacing naive character-ratio heuristics with `tiktoken` plus per-message chat framing (`+3` per message, `+3` reply priming) kept pre-flight input estimation error at 1.48%, while proving that output spend can only be reconciled post-call from actual `completion_tokens`. In Module 2, constructing token-exact haystacks revealed how quickly naive single-shot prompting fails once context limits are exceeded or facts sit in the middle of large payloads—sliding-window chunking with overlap and map-reduce extraction completely eliminated silent truncation and restored 100% recall at 100k tokens. Module 3 quantified the trade-off between diversity and reliability: raising temperature to 1.2 expanded output variety from 1/20 to 8/20 unique responses but degraded objective arithmetic accuracy from 100% to 85%, confirming that `temperature=0.0` (paired with Pydantic schema validation rather than assuming provider-level bit-determinism) is the right baseline for agent control loops. Module 4 demonstrated why provider-native function calling outperforms brittle hand-parsed JSON: schema-validated tool definitions allow independent functions (`get_weather` and `fx`) to run concurrently via `asyncio.gather` while `tool_call_id` correlation guarantees deterministic result stitching. Finally, Module 5 highlighted that caching and routing must be measured jointly against accuracy: keying caches strictly on model name, messages, and parameters prevented cross-model staleness, while conservative semantic similarity thresholds (`0.92`) avoided false hits across near-duplicate queries, cutting simulated 100-request spend by 92.62% with zero accuracy loss.
