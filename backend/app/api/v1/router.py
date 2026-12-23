"""V1 API router aggregating all platform endpoints plus system health/settings/auth/admin."""

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_app_settings, get_cache_service, get_llm_service
from app.api.v1.endpoints import (
    admin,
    agents,
    auth,
    context,
    dashboard,
    optimisation,
    reports,
    sampling,
    tokens,
    tools,
)
from app.core.config import Settings
from app.core.security import AuthenticatedUser, mask_secret, require_permission
from app.database.connection import get_db_session
from app.schemas.common import HealthResponse, SettingsResponse
from app.services.cache_service import CacheService
from app.services.llm_service import LLMService

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(admin.router)
api_router.include_router(dashboard.router)
api_router.include_router(tokens.router)
api_router.include_router(context.router)
api_router.include_router(sampling.router)
api_router.include_router(tools.router)
api_router.include_router(optimisation.router)
api_router.include_router(agents.router)
api_router.include_router(reports.router)


@api_router.get("/health", response_model=HealthResponse, tags=["System"])
async def health_check(
    session: AsyncSession = Depends(get_db_session),
    cache_service: CacheService = Depends(get_cache_service),
    llm_service: LLMService = Depends(get_llm_service),
) -> HealthResponse:
    db_status = "connected"
    try:
        await session.execute(text("SELECT 1"))
    except Exception:
        db_status = "error"

    redis_ok = await cache_service.ping()
    return HealthResponse(
        status="ok" if db_status == "connected" else "degraded",
        database=db_status,
        redis="connected" if redis_ok else "fallback_in_memory",
        provider_mode=llm_service.provider_mode,  # type: ignore[arg-type]
        details={"cache_stats": cache_service.get_stats()},
    )


@api_router.get("/settings", response_model=SettingsResponse, tags=["System"])
async def read_settings(
    settings: Settings = Depends(get_app_settings),
    _: AuthenticatedUser = Depends(require_permission("settings:read")),
) -> SettingsResponse:
    return SettingsResponse(
        small_model=settings.small_model,
        large_model=settings.large_model,
        embedding_model=settings.embedding_model,
        llm_mode=settings.llm_mode,
        effective_provider_mode=settings.effective_llm_mode,  # type: ignore[arg-type]
        has_live_api_key=settings.has_live_api_key,
        masked_api_key=mask_secret(settings.openai_api_key),
        max_upload_bytes=settings.max_upload_bytes,
        max_run_budget_usd=settings.max_run_budget_usd,
        max_agent_rounds=settings.max_agent_rounds,
        max_agent_retries=settings.max_agent_retries,
        rate_limit_requests_per_minute=settings.rate_limit_requests_per_minute,
        require_auth=settings.require_auth,
    )
