"""Security utilities: password hashing, JWT access/refresh tokens, RBAC guards, upload validation, and rate limiting."""

from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import os
from pathlib import Path
import secrets
import time
from typing import Callable, Deque, Dict, Optional
from uuid import UUID

from fastapi import Depends, HTTPException, Request, UploadFile, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.exceptions import RateLimitExceededError, ValidationError
from app.database.connection import get_db_session

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass
class AuthenticatedUser:
    """Authenticated principal resolved from JWT and live database state."""

    id: Optional[UUID]
    email: str
    full_name: str = ""
    roles: list[str] = field(default_factory=list)
    permissions: list[str] = field(default_factory=list)
    is_active: bool = True

    def has_permission(self, permission_code: str) -> bool:
        return permission_code in self.permissions

    def has_any_role(self, *role_names: str) -> bool:
        return any(role in self.roles for role in role_names)


def hash_password(password: str) -> str:
    """Hash password with PBKDF2-HMAC-SHA256 and a random 16-byte salt."""
    salt = os.urandom(16).hex()
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000).hex()
    return f"{salt}${digest}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt, expected_digest = stored_hash.split("$", 1)
    except ValueError:
        return False
    candidate = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000).hex()
    return hmac.compare_digest(candidate, expected_digest)


def create_access_token(
    subject: str,
    settings: Settings,
    email: str = "",
    roles: Optional[list[str]] = None,
    permissions: Optional[list[str]] = None,
    expires_minutes: Optional[int] = None,
) -> str:
    now = datetime.now(timezone.utc)
    ttl = expires_minutes if expires_minutes is not None else settings.access_token_expire_minutes
    payload = {
        "sub": subject,
        "email": email,
        "roles": roles or [],
        "permissions": permissions or [],
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=ttl)).timestamp()),
    }
    return jwt.encode(payload, settings.secret_key, algorithm="HS256")


def create_refresh_token() -> str:
    """Generate a cryptographically random opaque refresh token."""
    return secrets.token_urlsafe(48)


def hash_token(raw_token: str) -> str:
    """SHA-256 hash opaque tokens before storing in the database."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def decode_access_token(token: str, settings: Settings) -> Optional[dict]:
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
        if payload.get("type") not in (None, "access"):
            return None
        return payload
    except jwt.PyJWTError:
        return None


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> AuthenticatedUser:
    """Resolve authenticated user from Bearer JWT and verify active status & live RBAC permissions."""
    from app.models.entities import User
    from app.services.rbac_service import PERMISSION_DEFINITIONS, get_user_roles_and_permissions

    # Dev opt-out mode only when explicitly set REQUIRE_AUTH=false
    if not settings.require_auth and (not credentials or not credentials.credentials):
        return AuthenticatedUser(
            id=None,
            email="anonymous@local.dev",
            full_name="Anonymous Dev Session",
            roles=["admin"],
            permissions=list(PERMISSION_DEFINITIONS.keys()),
            is_active=True,
        )

    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload = decode_access_token(credentials.credentials, settings)
    if not payload or "sub" not in payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        user_uuid = UUID(str(payload["sub"]))
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Malformed token subject",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    user = await session.get(User, user_uuid)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account has been deactivated",
        )

    roles, permissions = await get_user_roles_and_permissions(session, user.id)
    return AuthenticatedUser(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        roles=roles,
        permissions=permissions,
        is_active=user.is_active,
    )


async def get_current_user_id(
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> Optional[str]:
    return str(current_user.id) if current_user.id else None


def require_permission(permission_code: str) -> Callable:
    """FastAPI dependency factory enforcing fine-grained RBAC permission with audit logging."""

    async def _checker(
        request: Request,
        current_user: AuthenticatedUser = Depends(get_current_user),
        session: AsyncSession = Depends(get_db_session),
    ) -> AuthenticatedUser:
        if not current_user.has_permission(permission_code):
            from app.services.rbac_service import log_audit_event

            await log_audit_event(
                session=session,
                user_id=current_user.id,
                action="access_denied",
                resource=f"{request.method} {request.url.path}",
                status="denied",
                details={
                    "required_permission": permission_code,
                    "user_roles": current_user.roles,
                },
            )
            await session.commit()
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permission denied: requires '{permission_code}'",
            )
        return current_user

    return _checker


def require_roles(*role_names: str) -> Callable:
    """FastAPI dependency factory enforcing membership in at least one listed role."""

    async def _checker(
        request: Request,
        current_user: AuthenticatedUser = Depends(get_current_user),
        session: AsyncSession = Depends(get_db_session),
    ) -> AuthenticatedUser:
        if not current_user.has_any_role(*role_names):
            from app.services.rbac_service import log_audit_event

            await log_audit_event(
                session=session,
                user_id=current_user.id,
                action="role_denied",
                resource=f"{request.method} {request.url.path}",
                status="denied",
                details={"required_roles": list(role_names), "user_roles": current_user.roles},
            )
            await session.commit()
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied: requires one of roles {list(role_names)}",
            )
        return current_user

    return _checker


class SlidingWindowRateLimiter:
    """In-memory per-client sliding-window rate limiter for expensive experiment runs."""

    def __init__(self) -> None:
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)

    def check(self, key: str, limit_per_minute: int) -> None:
        now = time.monotonic()
        cutoff = now - 60.0
        bucket = self._hits[key]
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= limit_per_minute:
            raise RateLimitExceededError(
                f"Rate limit exceeded ({limit_per_minute} requests/minute)"
            )
        bucket.append(now)


rate_limiter = SlidingWindowRateLimiter()


def enforce_rate_limit(request: Request, settings: Settings = Depends(get_settings)) -> None:
    client_host = request.client.host if request.client else "unknown"
    rate_limiter.check(f"{client_host}:{request.url.path}", settings.rate_limit_requests_per_minute)


async def read_validated_upload(file: UploadFile, settings: Settings) -> str:
    """Stream-read and validate uploaded text/markdown/csv/json files without unbounded memory."""
    filename = file.filename or "upload.txt"
    ext = Path(filename).suffix.lower()
    if ext not in settings.allowed_upload_extensions:
        raise ValidationError(
            f"Unsupported file extension '{ext}'. Allowed: {settings.allowed_upload_extensions}"
        )

    chunks: list[bytes] = []
    total_bytes = 0
    chunk_size = 64 * 1024
    while True:
        chunk = await file.read(chunk_size)
        if not chunk:
            break
        total_bytes += len(chunk)
        if total_bytes > settings.max_upload_bytes:
            raise ValidationError(
                f"Uploaded file exceeds maximum allowed size of {settings.max_upload_bytes} bytes"
            )
        chunks.append(chunk)

    raw = b"".join(chunks)
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValidationError("Uploaded file must be valid UTF-8 text") from exc


def mask_secret(value: str) -> str:
    """Redact API keys and tokens in logs or API responses."""
    if not value:
        return ""
    if len(value) <= 8:
        return "***"
    return f"{value[:4]}...{value[-4:]}"
