# API Documentation (`/api/v1`)

Interactive OpenAPI documentation is automatically served by FastAPI at `/docs` and `/redoc`.

## Authentication & Authorization

All endpoints except `/health` and `/auth/register`, `/auth/login`, `/auth/refresh`, `/auth/logout` require a valid `Authorization: Bearer <access_token>` JWT when `REQUIRE_AUTH=true` (the default). Fine-grained RBAC permissions are enforced via `require_permission(...)` with automatic `audit_logs` recording on denial (`403`).

## Endpoints

| Method | Path | Required Permission | Purpose |
|---|---|---|---|
| `GET` | `/api/v1/health` | Public | Check database, Redis cache status, and active `provider_mode`. |
| `POST` | `/api/v1/auth/register` | Public | Register a new account (always assigned least-privilege `viewer` role) and return token pair. |
| `POST` | `/api/v1/auth/login` | Public | Authenticate user and issue JWT access + opaque refresh token pair. |
| `POST` | `/api/v1/auth/refresh` | Public (Refresh Token) | Rotate refresh token and issue a fresh token pair. |
| `POST` | `/api/v1/auth/logout` | Public | Revoke refresh token in database. |
| `GET` | `/api/v1/auth/me` | Authenticated | Return current user profile, roles, and effective permissions. |
| `POST` | `/api/v1/auth/change-password` | Authenticated | Change password and revoke all existing refresh tokens. |
| `GET` | `/api/v1/admin/users` | `users:manage` | List all users and role assignments. |
| `POST` | `/api/v1/admin/users` | `users:manage` | Provision a user with specified RBAC roles. |
| `PATCH` | `/api/v1/admin/users/{user_id}/roles` | `users:manage` | Update a user's roles (admins cannot remove their own `admin` role). |
| `PATCH` | `/api/v1/admin/users/{user_id}/status` | `users:manage` | Activate/deactivate a user and revoke active refresh tokens. |
| `GET` | `/api/v1/admin/roles` | `users:manage` | List roles with their assigned permission codes. |
| `GET` | `/api/v1/admin/permissions` | `users:manage` | List all canonical permission codes. |
| `GET` | `/api/v1/admin/audit-logs` | `audit:read` | Inspect recent authentication and RBAC authorization events. |
| `GET` | `/api/v1/settings` | `settings:read` | Read-only platform configuration and safety guardrails (secrets masked). |
| `GET` | `/api/v1/dashboard/metrics` | `dashboard:read` | Aggregate totals: experiments, tokens, API spend, cache hit rate, savings, avg duration. |
| `POST` | `/api/v1/tokens/estimate` | `experiments:read` | Pre-flight token count & input/max-output USD cost estimate. |
| `POST` | `/api/v1/tokens/run` | `experiments:run` | Execute 20-prompt (or custom) token accounting benchmark via `TokenAgent`. |
| `GET` | `/api/v1/tokens/results/{run_id}` | `experiments:read` | Fetch persisted token comparison rows for a run. |
| `POST` | `/api/v1/context/run` | `experiments:run` | Execute 4x3 context window grid + sliding-window & map-reduce via `ContextAgent`. |
| `POST` | `/api/v1/context/upload` | `experiments:run` | Multipart upload (`.txt`, `.md`, `.csv`, `.json`) with size & JSON validation + context run. |
| `GET` | `/api/v1/context/results/{run_id}` | `experiments:read` | Fetch persisted context grid results for a run. |
| `POST` | `/api/v1/sampling/run` | `experiments:run` | Execute temperature × top_p sweep via `SamplingAgent`. |
| `GET` | `/api/v1/sampling/results/{run_id}` | `experiments:read` | Fetch persisted sampling metrics for a run. |
| `GET` | `/api/v1/tools/registry` | `experiments:read` | Inspect allowlisted native tool JSON schemas. |
| `POST` | `/api/v1/tools/run` | `experiments:run` | Execute multi-round native parallel tool calling via `ToolCallingAgent`. |
| `GET` | `/api/v1/tools/traces/{run_id}` | `experiments:read` | Fetch persisted tool calls and execution traces for a run. |
| `POST` | `/api/v1/optimisation/run` | `experiments:run` | Execute 100-request cache + model routing benchmark via `OptimisationAgent`. |
| `GET` | `/api/v1/optimisation/results/{run_id}` | `experiments:read` | Fetch persisted optimisation metrics for a run. |
| `GET` | `/api/v1/agents/status` | `agents:monitor` | List recent agent runs with state, duration, retries, and errors. |
| `GET` | `/api/v1/agents/{run_id}/logs` | `agents:monitor` | Fetch ordered structured `agent_logs` for a run. |
| `POST` | `/api/v1/agents/{run_id}/cancel` | `agents:cancel` | Mark an active run as cancelled. |
| `GET` | `/api/v1/reports` | `reports:read` | List generated CSV and JSON trace reports. |
| `GET` | `/api/v1/reports/{report_id}` | `reports:read` | Fetch metadata for a single report. |
| `GET` | `/api/v1/reports/{report_id}/download` | `reports:download` | Download a persisted report file (protected against path traversal). |
