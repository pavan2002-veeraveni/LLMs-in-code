# Testing Report

## 1. Backend Test Suite (`pytest`)

- **Command**: `cd backend && pytest -v` (configured via `backend/pytest.ini`)
- **Provider Mode**: `simulated` (isolated SQLite async DB per test function via `tmp_path`)
- **Results**: **20 passed, 0 failed**
  - `tests/test_api_integration.py` (3 tests): `/health`, `/settings`, full 5-module end-to-end persistence & report download, invalid upload extension rejection (`422`).
  - `tests/test_auth_rbac.py` (5 tests): unauthenticated `401` enforcement, viewer least-privilege registration & `403`, admin user/role/status management + engineer permissions + deactivation + self-demotion guard + audit logs, refresh token rotation/logout revocation, and password-change token invalidation.
  - `tests/test_modules_unit.py` (7 tests): token estimation & `<=2%` error formula, USD cost precision, token-exact haystack sizing (`±10` tokens across BPE boundaries) + sliding-window recovery at `100k`, sampling diversity vs accuracy, tool allowlist & Pydantic validation, parallel tool execution & `tool_call_id` mapping, model/parameter-isolated SHA-256 cache keys & routing policy.
  - `tests/test_security_and_edge_cases.py` (5 tests): report download path-traversal block (`403`), context upload malformed grid JSON (`422`) & valid `.txt` upload (`200`), Topic 3 benchmark cost recomputation from DB `sampling_results`, active run cancellation lifecycle (`agents/{run_id}/cancel`), and semantic cache false-hit sensitivity (`0.92` strict vs `0.40` loose threshold).

## 2. Frontend Test Suite (`vitest`) & Production Build

- **Unit/Component Tests**: `cd frontend && npm test`
  - **Test Results**: **6 passed, 0 failed** (`src/__tests__/App.test.tsx`: unauthenticated redirect to Login, authenticated Dashboard metrics + chart, viewer RBAC sidebar filtering + disabled Run Experiment button, admin Token Accounting estimate/benchmark + Access Control RBAC Console, API error banner, Settings password-mismatch validation).
- **Production Build**: `cd frontend && npm run build` (`tsc && vite build`)
  - **Result**: Verified clean TypeScript check and production Vite bundle.

## 3. Live Provider & Infrastructure Smoke Tests

- **Status**: **Pending external environment** — `OPENAI_API_KEY` is unset (app runs explicitly in `provider_mode="simulated"`), Docker Desktop is not installed locally, and local PostgreSQL/Redis daemons are not running on `5432`/`6379` (app automatically runs on SQLite + in-memory cache fallback). All live OpenAI SDK, PostgreSQL Alembic migration, Redis caching, and Docker Compose configurations are implemented and ready.
