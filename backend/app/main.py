"""FastAPI application entrypoint."""

from contextlib import asynccontextmanager
import time

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.exceptions import (
    PlatformError,
    http_exception_handler,
    platform_exception_handler,
    unhandled_exception_handler,
)
from app.core.logging import configure_logging, get_logger
from app.database.connection import init_db

settings = get_settings()
configure_logging(settings.log_level)
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    await init_db(settings)
    logger.info("platform_started", provider_mode=settings.effective_llm_mode)
    yield
    logger.info("platform_shutdown")


app = FastAPI(
    title="Agentic LLM Engineering & Optimisation Platform",
    version="1.0.0",
    description="Topic 6 Hands-On Assessment Platform: Token Accounting, Context Window, Sampling, Native Tools, Cost Optimisation",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_logging_middleware(request: Request, call_next):
    started = time.perf_counter()
    response = await call_next(request)
    duration_ms = round((time.perf_counter() - started) * 1000.0, 2)
    logger.info(
        "http_request",
        method=request.method,
        path=request.url.path,
        status_code=response.status_code,
        duration_ms=duration_ms,
    )
    return response


app.add_exception_handler(PlatformError, platform_exception_handler)
app.add_exception_handler(HTTPException, http_exception_handler)
app.add_exception_handler(Exception, unhandled_exception_handler)

app.include_router(api_router, prefix="/api/v1")


@app.get("/")
async def root() -> dict:
    return {
        "name": "Agentic LLM Engineering & Optimisation Platform",
        "docs": "/docs",
        "api_prefix": "/api/v1",
    }
