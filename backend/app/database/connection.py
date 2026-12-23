"""Async SQLAlchemy engine, session factory, and database initialization helpers."""

from collections.abc import AsyncGenerator
import os
from typing import Any, Optional

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool

from app.core.config import Settings, get_settings
from app.database.base import Base

_engine: Optional[AsyncEngine] = None
_session_factory: Optional[async_sessionmaker[AsyncSession]] = None
_db_initialized = False


def get_engine(settings: Optional[Settings] = None) -> AsyncEngine:
    global _engine
    if _engine is None:
        cfg = settings or get_settings()
        target_url = cfg.async_database_url
        connect_args: dict[str, Any] = {}
        engine_kwargs: dict[str, Any] = {"echo": False, "future": True}

        if target_url.startswith("sqlite"):
            connect_args["check_same_thread"] = False
        else:
            if cfg.database_ssl_required:
                connect_args["ssl"] = "require"
            # On serverless (Vercel), NullPool avoids stale connections across frozen containers
            if os.getenv("VERCEL"):
                engine_kwargs["poolclass"] = NullPool
            else:
                engine_kwargs["pool_pre_ping"] = True

        _engine = create_async_engine(
            target_url,
            connect_args=connect_args,
            **engine_kwargs,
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
    global _engine, _session_factory, _db_initialized
    _engine = None
    _session_factory = None
    _db_initialized = False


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


async def _bootstrap_env_admin(session: AsyncSession, cfg: Settings) -> None:
    """Optionally create an initial admin account when SEED_ADMIN_EMAIL & SEED_ADMIN_PASSWORD are set."""
    email = cfg.seed_admin_email.strip().lower()
    password = cfg.seed_admin_password
    if not email or not password or "@" not in email or len(password) < 8:
        return
    from app.core.security import hash_password
    from app.models.entities import User
    from app.services.rbac_service import assign_roles_to_user

    existing = (await session.execute(select(User).where(User.email == email))).scalar_one_or_none()
    if existing:
        return
    user = User(
        email=email,
        full_name="Platform Administrator",
        password_hash=hash_password(password),
        is_active=True,
    )
    session.add(user)
    await session.flush()
    await assign_roles_to_user(session, user.id, ["admin"])


async def init_db(settings: Optional[Settings] = None) -> None:
    """Create tables if they do not exist and idempotently seed RBAC roles & permissions."""
    global _db_initialized
    import app.models.entities  # noqa: F401
    from app.services.rbac_service import seed_rbac

    cfg = settings or get_settings()
    engine = get_engine(cfg)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        if cfg.async_database_url.startswith("sqlite"):
            await _ensure_sqlite_user_columns(conn)

    factory = get_session_factory(cfg)
    async with factory() as session:
        await seed_rbac(session)
        await _bootstrap_env_admin(session, cfg)
        await session.commit()
    _db_initialized = True


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency yielding an async database session with transaction safety."""
    if not _db_initialized:
        await init_db()
    factory = get_session_factory()
    async with factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
