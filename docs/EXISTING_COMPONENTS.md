# Existing Components Inventory

## Overview

Inspection of `c:\Users\chinn\Downloads\LLMs in code` confirmed a minimal starter workspace with only editor configuration present. All application components, starter assessment modules, tests, and documentation must be structured cleanly from the specification.

## Component Classification Matrix

| Component | Path | Status | Classification | Notes |
|---|---|---|---|---|
| VS Code Settings | `.vscode/settings.json` | Existing | **Reuse** | Preserve existing editor exclusions untouched. |
| Backend Application | `backend/app/*` | Missing | **Create new** | Modular FastAPI application, core config/security/logging/exceptions, routers, services, agents, repositories, models, schemas. |
| Database & Migrations | `backend/app/models/*`, `backend/alembic/*` | Missing | **Create new** | 12-table PostgreSQL schema matching ERD with UUID PKs, JSONB, UTC timestamps, indexes, and Alembic migrations. |
| Agent Orchestrator | `backend/app/agents/*` | Missing | **Create new** | Supervisor Agent + 5 specialized agents (`token`, `context`, `sampling`, `tool_calling`, `optimisation`) with bounded retry loops. |
| Assessment Experiments | `backend/experiments/*` | Spec Starter | **Extend** | Extend the 5 assessment starter scripts (`tokens.py`, `context.py`, `sampling.py`, `native_tools.py`, `router_cache.py`) into standalone CLI-runnable + platform-integrated modules. |
| Frontend Application | `frontend/src/*` | Missing | **Create new** | React + Vite + TypeScript + Tailwind CSS + Recharts + Axios dashboard covering all 9 required pages. |
| Test Suites | `backend/tests/*`, `frontend/src/__tests__/*` | Missing | **Create new** | Pytest backend unit/integration suites and Vitest frontend component/service tests. |
| Containerization | `backend/Dockerfile`, `frontend/Dockerfile`, `docker-compose.yml` | Missing | **Create new** | Multi-service orchestration with PostgreSQL, Redis, FastAPI backend, and Vite/Nginx frontend. |
| Documentation & Reports | `docs/*`, `reports/*`, `traces/*`, `README.md` | Missing | **Create new** | Full architecture docs, structured JSON traces, CSV/Markdown experiment reports, and assessment reflection. |
