"""FastAPI dependency providers."""

from functools import lru_cache

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.database.connection import get_db_session
from app.repositories.experiment_repo import ExperimentRepository
from app.services.cache_service import CacheService
from app.services.llm_service import LLMService
from app.services.report_service import ReportService


@lru_cache
def get_llm_service() -> LLMService:
    return LLMService(get_settings())


@lru_cache
def get_cache_service() -> CacheService:
    return CacheService(get_settings())


@lru_cache
def get_report_service() -> ReportService:
    return ReportService(get_settings())


def get_repository(session: AsyncSession = Depends(get_db_session)) -> ExperimentRepository:
    return ExperimentRepository(session)


def get_app_settings() -> Settings:
    return get_settings()
