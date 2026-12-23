# Database Design — 18-Table PostgreSQL Schema (Core + Auth & RBAC)

## Overview

All core entities use UUID v4 primary keys (`uuid`), timezone-aware UTC timestamps (`timestamptz`), foreign-key cascade rules, and `JSONB` payloads on PostgreSQL (transparently mapped to `JSON` via `JSONBType` for SQLite test runs).

## Core Assessment Tables (12 Tables)

| Table | Primary Key | Foreign Keys | Purpose |
|---|---|---|---|
| `users` | `id` (UUID) | — | Platform accounts (`email`, `full_name`, `password_hash`, `is_active`, `created_at`, `updated_at`). |
| `experiments` | `id` (UUID) | `user_id -> users.id` | Logical experiment definitions (`experiment_type`, `name`). |
| `experiment_runs` | `id` (UUID) | `experiment_id -> experiments.id` | Individual executions (`status`, `configuration` JSONB, `started_at`, `completed_at`). |
| `token_usage` | `id` (UUID) | `run_id -> experiment_runs.id` | Module 1 per-prompt `predicted_tokens`, `actual_tokens`, `error_pct`, `actual_cost`. |
| `context_results` | `id` (UUID) | `run_id -> experiment_runs.id` | Module 2 grid results (`document_tokens`, `needle_position`, `retrieval_success`, `accuracy`, `strategy`, `truncated`). |
| `sampling_results` | `id` (UUID) | `run_id -> experiment_runs.id` | Module 3 sweep rows (`temperature`, `top_p`, `unique_outputs`, `accuracy`, `modal_share`, `duration_ms`, `outputs_payload`). |
| `tool_calls` | `id` (UUID) | `run_id -> experiment_runs.id` | Module 4 model-requested tool calls (`tool_name`, `tool_call_id`, `arguments`, `status`, `round_index`). |
| `tool_execution_traces` | `id` (UUID) | `tool_call_id -> tool_calls.id` | Tool outputs (`result` JSONB, `executed_at`, `duration_ms`). |
| `cache_metrics` | `id` (UUID) | `run_id -> experiment_runs.id` | Module 5 hit/miss, baseline vs optimised cost & accuracy, and `semantic_false_hits`. |
| `model_usage` | `id` (UUID) | `run_id -> experiment_runs.id` | Per-model token and USD cost ledger (`model_name`, `input_tokens`, `output_tokens`, `cost`). |
| `agent_logs` | `id` (UUID) | `run_id -> experiment_runs.id` | Structured Supervisor/Agent lifecycle audit events (`agent_name`, `event_type`, `metadata`). |
| `reports` | `id` (UUID) | `experiment_id -> experiments.id` | Paths and types of generated CSV/JSON/Markdown report artifacts. |

## Authentication & RBAC Tables (6 Tables)

| Table | Primary Key | Foreign Keys | Purpose |
|---|---|---|---|
| `roles` | `id` (UUID) | — | Canonical RBAC roles (`admin`, `engineer`, `viewer`). |
| `permissions` | `id` (UUID) | — | Fine-grained permission codes (`dashboard:read`, `experiments:read`, `experiments:run`, `agents:monitor`, `agents:cancel`, `reports:read`, `reports:download`, `settings:read`, `settings:write`, `users:manage`, `audit:read`). |
| `role_permissions` | `(role_id, permission_id)` | `roles.id`, `permissions.id` | Many-to-many role-to-permission assignments. |
| `user_roles` | `(user_id, role_id)` | `users.id`, `roles.id` | Many-to-many user-to-role assignments. |
| `refresh_tokens` | `id` (UUID) | `user_id -> users.id` | Hashed opaque refresh tokens with rotation, expiry, and revocation tracking. |
| `audit_logs` | `id` (UUID) | `user_id -> users.id` | Immutable authentication, RBAC change, and access-denied security audit trail. |

## Migrations

Alembic configuration resides in `backend/alembic.ini` with sequential migrations:
- `001_initial_schema.py` — 12 core platform tables.
- `002_rbac_auth.py` — extends `users` and creates the 6 Authentication & RBAC tables.

Run `alembic upgrade head` against PostgreSQL before starting the API server in production.
