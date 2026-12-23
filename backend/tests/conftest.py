"""Pytest fixtures for isolated SQLite-backed async DB and FastAPI integration testing."""

import os
from pathlib import Path
import sys
from typing import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

os.environ["LLM_MODE"] = "simulated"
os.environ["REQUIRE_AUTH"] = "false"
os.environ["RATE_LIMIT_REQUESTS_PER_MINUTE"] = "500"
os.environ["REDIS_URL"] = "redis://127.0.0.1:6399/15"

from app.api.deps import get_cache_service, get_llm_service, get_report_service  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.database.connection import get_engine, init_db, reset_engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest_asyncio.fixture(scope="function")
async def test_client(tmp_path: Path) -> AsyncGenerator[AsyncClient, None]:
    db_file = tmp_path / "test_platform.db"
    os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{db_file.as_posix()}"
    os.environ["SYNC_DATABASE_URL"] = f"sqlite:///{db_file.as_posix()}"
    os.environ["TRACES_DIR"] = str(tmp_path / "traces")
    os.environ["REPORTS_DIR"] = str(tmp_path / "reports")

    get_settings.cache_clear()
    get_llm_service.cache_clear()
    get_cache_service.cache_clear()
    get_report_service.cache_clear()
    reset_engine()

    cfg = get_settings()
    await init_db(cfg)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client

    engine = get_engine(cfg)
    await engine.dispose()
    reset_engine()
