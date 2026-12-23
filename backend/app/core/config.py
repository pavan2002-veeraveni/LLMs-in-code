"""Application configuration backed by environment variables."""

from functools import lru_cache
import os
from pathlib import Path
from typing import List
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_ROOT = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_ROOT.parent
IS_VERCEL = bool(os.getenv("VERCEL"))
WRITABLE_ROOT = Path("/tmp") if IS_VERCEL else PROJECT_ROOT
DEFAULT_SQLITE_PATH = (WRITABLE_ROOT / "platform.db").as_posix()


def _normalize_async_pg_url(raw_url: str) -> tuple[str, bool]:
    """
    Convert postgres:// or postgresql:// URLs (e.g., Neon/Vercel Postgres) to
    postgresql+asyncpg:// and strip libpq-only query params (sslmode/channel_binding).
    Returns (normalized_url, ssl_required).
    """
    url = raw_url.strip()
    if url.startswith("sqlite"):
        return url, False
    ssl_required = False
    if url.startswith("postgres://"):
        url = "postgresql+asyncpg://" + url[len("postgres://") :]
    elif url.startswith("postgresql://") and "+asyncpg" not in url.split("://", 1)[0]:
        url = "postgresql+asyncpg://" + url[len("postgresql://") :]

    parts = urlsplit(url)
    query_pairs = parse_qsl(parts.query, keep_blank_values=True)
    kept_pairs: list[tuple[str, str]] = []
    for k, v in query_pairs:
        kl = k.lower()
        if kl == "sslmode":
            if v.lower() in {"require", "verify-ca", "verify-full"}:
                ssl_required = True
            continue
        if kl == "channel_binding":
            continue
        kept_pairs.append((k, v))

    clean_url = urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(kept_pairs), parts.fragment))
    return clean_url, ssl_required


class Settings(BaseSettings):
    """Typed platform configuration loaded from environment or .env."""

    model_config = SettingsConfigDict(
        env_file=(str(BACKEND_ROOT / ".env"), str(PROJECT_ROOT / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Database & Cache
    database_url: str = Field(
        default_factory=lambda: (
            os.getenv("DATABASE_URL")
            or os.getenv("POSTGRES_URL")
            or f"sqlite+aiosqlite:///{DEFAULT_SQLITE_PATH}"
        )
    )
    sync_database_url: str = Field(
        default_factory=lambda: (
            os.getenv("SYNC_DATABASE_URL")
            or os.getenv("DATABASE_URL_UNPOOLED")
            or os.getenv("POSTGRES_URL_NON_POOLING")
            or f"sqlite:///{DEFAULT_SQLITE_PATH}"
        )
    )
    redis_url: str = Field(
        default_factory=lambda: (
            os.getenv("REDIS_URL")
            or os.getenv("KV_URL")
            or "redis://localhost:6379/0"
        )
    )

    # LLM Provider
    openai_api_key: str = Field(default="")
    openai_base_url: str = Field(default="")
    small_model: str = Field(default="gpt-4o-mini")
    large_model: str = Field(default="gpt-4o")
    embedding_model: str = Field(default="text-embedding-3-small")
    llm_mode: str = Field(
        default="auto",
        description="auto (live if OPENAI_API_KEY set else simulated), live, or simulated",
    )

    # API Server
    api_host: str = Field(default="0.0.0.0")
    api_port: int = Field(default=8000)
    log_level: str = Field(default="INFO")
    secret_key: str = Field(default="dev-only-secret-key-change-in-production")
    cors_origins: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000"
    )

    # Security & Guardrails
    max_upload_bytes: int = Field(default=10 * 1024 * 1024)
    allowed_upload_extensions: List[str] = Field(
        default_factory=lambda: [".txt", ".md", ".csv", ".json"]
    )
    max_run_budget_usd: float = Field(default=5.0)
    max_agent_rounds: int = Field(default=5)
    max_agent_retries: int = Field(default=2)
    rate_limit_requests_per_minute: int = Field(default=60)
    request_timeout_seconds: float = Field(default=60.0)
    require_auth: bool = Field(default=True)
    access_token_expire_minutes: int = Field(default=30)
    refresh_token_expire_days: int = Field(default=7)
    default_register_role: str = Field(default="viewer")

    # Optional env-driven bootstrap admin (no hardcoded prod passwords)
    seed_admin_email: str = Field(default="")
    seed_admin_password: str = Field(default="")

    # Artifact paths (use /tmp on Vercel read-only serverless filesystem)
    traces_dir: Path = Field(default_factory=lambda: WRITABLE_ROOT / "traces")
    reports_dir: Path = Field(default_factory=lambda: WRITABLE_ROOT / "reports")

    @property
    def async_database_url(self) -> str:
        url, _ = _normalize_async_pg_url(self.database_url)
        return url

    @property
    def database_ssl_required(self) -> bool:
        _, ssl_req = _normalize_async_pg_url(self.database_url)
        return ssl_req

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def has_live_api_key(self) -> bool:
        key = (self.openai_api_key or "").strip()
        return bool(key) and not key.startswith("sk-your-") and key != "changeme"

    @property
    def effective_llm_mode(self) -> str:
        mode = (self.llm_mode or "auto").lower()
        if mode == "live":
            return "live"
        if mode == "simulated":
            return "simulated"
        return "live" if self.has_live_api_key else "simulated"


@lru_cache
def get_settings() -> Settings:
    return Settings()
