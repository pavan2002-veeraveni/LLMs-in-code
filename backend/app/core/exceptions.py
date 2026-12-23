"""Custom platform exceptions and FastAPI exception handlers."""

from fastapi import HTTPException, Request, status
from fastapi.responses import JSONResponse


class PlatformError(Exception):
    """Base domain exception."""

    def __init__(self, message: str, status_code: int = 400, code: str = "platform_error"):
        self.message = message
        self.status_code = status_code
        self.code = code
        super().__init__(message)


class BudgetExceededError(PlatformError):
    def __init__(self, message: str = "Estimated run cost exceeds configured budget"):
        super().__init__(message, status_code=402, code="budget_exceeded")


class RateLimitExceededError(PlatformError):
    def __init__(self, message: str = "Rate limit exceeded for expensive endpoint"):
        super().__init__(message, status_code=429, code="rate_limit_exceeded")


class ValidationError(PlatformError):
    def __init__(self, message: str):
        super().__init__(message, status_code=422, code="validation_error")


class NotFoundError(PlatformError):
    def __init__(self, message: str):
        super().__init__(message, status_code=404, code="not_found")


class ProviderConfigurationError(PlatformError):
    def __init__(self, message: str):
        super().__init__(message, status_code=503, code="provider_not_configured")


async def platform_exception_handler(_: Request, exc: PlatformError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"code": exc.code, "message": exc.message}},
    )


async def http_exception_handler(_: Request, exc: HTTPException) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"code": "http_error", "message": str(exc.detail)}},
    )


async def unhandled_exception_handler(_: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": {
                "code": "internal_server_error",
                "message": "An unexpected internal error occurred.",
            }
        },
    )
