# Codebase Analysis — Topic 6 Agentic LLM Engineering Platform

## 1. Inspection Summary

- **Workspace Path**: `c:\Users\chinn\Downloads\LLMs in code`
- **Repository State**: Greenfield project workspace containing only `.vscode/settings.json` (261 bytes, standard editor file exclusions for `.git`, `.svn`, `.hg`, `.DS_Store`, `Thumbs.db`, etc.).
- **Local Runtime Environment**:
  - Python `3.13.15` (`pip`, `uv`, `pytest` available)
  - Node.js `v24.13.0` (`npm 11.6.2`)
  - Docker CLI: Not installed in current PATH (`docker` command not recognized)
  - `OPENAI_API_KEY`: Not set in current shell environment

## 2. Structural Assessment

| Area | Current State | Finding |
|---|---|---|
| Frontend | Absent | No `frontend/` directory or `package.json` exists yet. Must be scaffolded with React, Vite, TypeScript, Tailwind CSS, Recharts, and Axios. |
| Backend | Absent | No `backend/` directory exists yet. Must be built with FastAPI, Pydantic v2, SQLAlchemy, Alembic, OpenAI SDK, and `tiktoken`. |
| Database | Absent | No ORM models or migrations exist. Target schema has 12 tables with UUID PKs, JSONB payloads, and UTC timestamps. |
| Caching | Absent | Redis client/fallback layer must be built for exact-match and semantic caching plus cache stats. |
| Authentication | Absent | `users` table and JWT/API security utilities required by target architecture and ERD. |
| LLM Integration | Absent | No existing provider client or token counter. Must support live OpenAI API calls plus deterministic/mocked test provider mode when offline. |
| Agent Framework | Absent | No competing agent framework present; clean custom Supervisor + 5 specialized agents architecture will be implemented with bounded loops and retry limits. |
| Starter Code | Provided in Assessment Spec | Five starter modules (`tokens.py`, `context.py`, `sampling.py`, `native_tools.py`, `router_cache.py`) require extension, bug fixing (e.g., token-aware haystack sizing, error handling, `tool_call_id` preservation, model-aware cache keys), and platform integration. |

## 3. Architectural Conflicts & Constraints

1. **Docker Unavailable Locally**: `docker` is not installed on the local host; therefore `Dockerfile`s and `docker-compose.yml` will be authored cleanly and validated via static/syntax checks while local verification runs directly via Python and Node.js.
2. **Offline / Unauthenticated LLM Execution**: Because `OPENAI_API_KEY` is absent in the workspace environment, the backend must never fabricate live API results. Live provider calls must require a configured `OPENAI_API_KEY`, while automated unit/integration tests and reproducible offline simulation harnesses use clearly labeled mocked/simulated providers (never reported as live API calls).
3. **Database Portability**: Production targets PostgreSQL (`DATABASE_URL` with `postgresql+asyncpg` / `psycopg`), while local/CI test execution without a running Postgres daemon should also be testable via SQLite or configured Postgres without bypassing SQLAlchemy repository abstractions.
4. **Starter Code Limitations to Fix**:
   - `tokens.py`: Uses hardcoded `len(ENC.encode(m["content"])) + 4 + 3` without accounting for role tokens, name fields, or model-specific encodings (`o200k_base` vs `cl100k_base`).
   - `context.py`: `haystack()` multiplies `words` by an integer factor `(tokens // len(ENC.encode(filler)) + 1)`, which can overshoot or undershoot exact target token counts; also slices `open("long_doc.txt").read()[:2000]` without validating file existence or exact token sizing.
   - `sampling.py`: Does not evaluate objective-answer accuracy alongside diversity/unique-output rate, and does not retain full structured run records or execution latency.
   - `native_tools.py`: Executes tool calls sequentially (`for call in m.tool_calls:`) instead of concurrently (`asyncio.gather` / thread pool) and lacks argument validation, allowlist checks, structured JSON trace capture, and graceful JSON error handling.
   - `router_cache.py`: Uses naive keyword + length heuristic without configurable policy, tracks estimated spend rather than actual API usage cost, writes unguarded local `cache.json` synchronously, and lacks semantic caching evaluation.
