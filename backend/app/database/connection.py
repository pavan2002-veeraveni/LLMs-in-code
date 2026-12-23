"""Async SQLAlchemy engine, session factory, and database initialization helpers."""

from collections.abc import AsyncGenerator
from typing import Optional

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import Settings, get_settings
from app.database.base import Base

_engine: Optional[AsyncEngine] = None
_session_factory: Optional[async_sessionmaker[AsyncSession]] = None


def get_engine(settings: Optional[Settings] = None) -> AsyncEngine:
    global _engine
    if _engine is None:
        cfg = settings or get_settings()
        connect_args = {}
        if cfg.database_url.startswith("sqlite"):
            connect_args["check_same_thread"] = False
        _engine = create_async_engine(
            cfg.database_url,
            echo=False,
            future=True,
            pool_pre_ping=True,
            connect_args=connect_args,
        )
    return _engine


def get_session_factory(settings: Optional[Settings] = None) -> async_sessionmaker[AsyncSession]:
    global _session_factory
    if _session_factory is None:
        _session_factory = async_sessionmaker(
            bind=get_engine(settings),
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=False,
        )
    return _session_factory


def reset_engine() -> None:
    """Reset cached engine/sessionmaker (useful in isolated tests)."""
    global _engine, _session_factory
    _engine = None
    _session_factory = None


async def _ensure_sqlite_user_columns(conn) -> None:
    """Upgrade legacy SQLite users table in place when RBAC columns are missing."""
    rows = (await conn.execute(text("PRAGMA table_info(users)"))).fetchall()
    existing_cols = {row[1] for row in rows}
    if not existing_cols:
        return
    if "full_name" not in existing_cols:
        await conn.execute(text("ALTER TABLE users ADD COLUMN full_name VARCHAR(255) NOT NULL DEFAULT ''"))
    if "is_active" not in existing_cols:
        await conn.execute(text("ALTER TABLE users ADD COLUMN is_active BOOLEAN NOT NULL DEFAULT 1"))
    if "updated_at" not in existing_cols:
        await conn.execute(
            text("ALTER TABLE users ADD COLUMN updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP")
        )


async def init_db(settings: Optional[Settings] = None) -> None:
    """Create tables if they do not exist and idempotently seed RBAC roles & permissions."""
    import app.models.entities  # noqa: F401
    from app.services.rbac_service import seed_rbac

    cfg = settings or get_settings()
    engine = get_engine(cfg)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        if cfg.database_url.startswith("sqlite"):
            await _ensure_sqlite_user_columns(conn)

    factory = get_session_factory(cfg)
    async with factory() as session:
        await seed_rbac(session)
        await session.commit()


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency yielding an async database session with transaction safety."""
    factory = get_session_factory()
    async with factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
