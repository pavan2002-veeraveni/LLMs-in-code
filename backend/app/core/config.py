"""Application configuration backed by environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_ROOT = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_ROOT.parent


class Settings(BaseSettings):
    """Typed platform configuration loaded from environment or .env."""

    model_config = SettingsConfigDict(
        env_file=(str(BACKEND_ROOT / ".env"), str(PROJECT_ROOT / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Database & Cache
    database_url: str = Field(
        default=f"sqlite+aiosqlite:///{(BACKEND_ROOT / 'platform.db').as_posix()}"
    )
    sync_database_url: str = Field(
        default=f"sqlite:///{(BACKEND_ROOT / 'platform.db').as_posix()}"
    )
    redis_url: str = Field(default="redis://localhost:6379/0")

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

    # Artifact paths
    traces_dir: Path = Field(default=PROJECT_ROOT / "traces")
    reports_dir: Path = Field(default=PROJECT_ROOT / "reports")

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
