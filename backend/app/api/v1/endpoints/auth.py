"""Authentication endpoints: register, login, refresh token rotation, logout, me, password change."""

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_app_settings
from app.core.config import Settings
from app.core.security import (
    AuthenticatedUser,
    create_access_token,
    create_refresh_token,
    get_current_user,
    hash_password,
    hash_token,
    verify_password,
)
from app.database.base import utc_now
from app.database.connection import get_db_session
from app.models.entities import RefreshToken, User
from app.schemas.auth import (
    ChangePasswordRequest,
    LoginRequest,
    LogoutRequest,
    RefreshTokenRequest,
    RegisterRequest,
    TokenPairResponse,
    UserProfileResponse,
)
from app.services.rbac_service import (
    assign_roles_to_user,
    build_user_profile,
    log_audit_event,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _normalize_dt(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


async def _issue_token_pair(
    session: AsyncSession, user: User, settings: Settings
) -> TokenPairResponse:
    profile_data = await build_user_profile(session, user)
    access_token = create_access_token(
        subject=str(user.id),
        settings=settings,
        email=user.email,
        roles=profile_data["roles"],
        permissions=profile_data["permissions"],
    )
    raw_refresh = create_refresh_token()
    expires_at = utc_now() + timedelta(days=settings.refresh_token_expire_days)
    session.add(
        RefreshToken(
            user_id=user.id,
            token_hash=hash_token(raw_refresh),
            expires_at=expires_at,
            revoked=False,
        )
    )
    await session.flush()
    return TokenPairResponse(
        access_token=access_token,
        refresh_token=raw_refresh,
        expires_in=settings.access_token_expire_minutes * 60,
        user=UserProfileResponse(**profile_data),
    )


@router.post("/register", response_model=TokenPairResponse, status_code=status.HTTP_201_CREATED)
async def register_user(
    payload: RegisterRequest,
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_app_settings),
) -> TokenPairResponse:
    email_norm = payload.email.strip().lower()
    if "@" not in email_norm:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Valid email address required",
        )
    existing = (
        await session.execute(select(User).where(User.email == email_norm))
    ).scalar_one_or_none()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered",
        )

    user = User(
        email=email_norm,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        is_active=True,
    )
    session.add(user)
    await session.flush()

    # Self-registration always receives the least-privilege configured default role (viewer)
    await assign_roles_to_user(session, user.id, [settings.default_register_role])
    await log_audit_event(
        session=session,
        user_id=user.id,
        action="auth_register",
        resource="POST /api/v1/auth/register",
        status="success",
        details={"assigned_role": settings.default_register_role},
    )
    return await _issue_token_pair(session, user, settings)


@router.post("/login", response_model=TokenPairResponse)
async def login_user(
    payload: LoginRequest,
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_app_settings),
) -> TokenPairResponse:
    email_norm = payload.email.strip().lower()
    user = (
        await session.execute(select(User).where(User.email == email_norm))
    ).scalar_one_or_none()

    if not user or not verify_password(payload.password, user.password_hash):
        await log_audit_event(
            session=session,
            user_id=user.id if user else None,
            action="auth_login",
            resource="POST /api/v1/auth/login",
            status="failed",
            details={"email": email_norm},
        )
        await session.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    if not user.is_active:
        await log_audit_event(
            session=session,
            user_id=user.id,
            action="auth_login",
            resource="POST /api/v1/auth/login",
            status="denied",
            details={"reason": "inactive_account"},
        )
        await session.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated. Contact an administrator.",
        )

    await log_audit_event(
        session=session,
        user_id=user.id,
        action="auth_login",
        resource="POST /api/v1/auth/login",
        status="success",
        details={"email": user.email},
    )
    return await _issue_token_pair(session, user, settings)


@router.post("/refresh", response_model=TokenPairResponse)
async def refresh_tokens(
    payload: RefreshTokenRequest,
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_app_settings),
) -> TokenPairResponse:
    token_hash = hash_token(payload.refresh_token)
    stored = (
        await session.execute(select(RefreshToken).where(RefreshToken.token_hash == token_hash))
    ).scalar_one_or_none()

    if not stored or stored.revoked or _normalize_dt(stored.expires_at) < utc_now():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid, revoked, or expired refresh token",
        )

    user = await session.get(User, stored.user_id)
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account unavailable or deactivated",
        )

    # Rotate refresh token (revoke old token immediately)
    stored.revoked = True
    await session.flush()
    return await _issue_token_pair(session, user, settings)


@router.post("/logout")
async def logout_user(
    payload: LogoutRequest,
    session: AsyncSession = Depends(get_db_session),
) -> dict:
    revoked = False
    if payload.refresh_token:
        token_hash = hash_token(payload.refresh_token)
        stored = (
            await session.execute(select(RefreshToken).where(RefreshToken.token_hash == token_hash))
        ).scalar_one_or_none()
        if stored and not stored.revoked:
            stored.revoked = True
            revoked = True
            await log_audit_event(
                session=session,
                user_id=stored.user_id,
                action="auth_logout",
                resource="POST /api/v1/auth/logout",
                status="success",
            )
    return {"logged_out": True, "token_revoked": revoked}


@router.get("/me", response_model=UserProfileResponse)
async def get_me(
    current_user: AuthenticatedUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> UserProfileResponse:
    if not current_user.id:
        return UserProfileResponse(
            id="00000000-0000-0000-0000-000000000000",  # type: ignore[arg-type]
            email=current_user.email,
            full_name=current_user.full_name,
            is_active=True,
            roles=current_user.roles,
            permissions=current_user.permissions,
            created_at=utc_now(),
        )
    user = await session.get(User, current_user.id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return UserProfileResponse(**(await build_user_profile(session, user)))


@router.post("/change-password")
async def change_password(
    payload: ChangePasswordRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> dict:
    if not current_user.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Anonymous session cannot change password")
    user = await session.get(User, current_user.id)
    if not user or not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect")

    user.password_hash = hash_password(payload.new_password)
    # Revoke all existing refresh tokens on password change
    tokens = (
        await session.execute(select(RefreshToken).where(RefreshToken.user_id == user.id, RefreshToken.revoked == False))  # noqa: E712
    ).scalars().all()
    for t in tokens:
        t.revoked = True
    await log_audit_event(
        session=session,
        user_id=user.id,
        action="auth_password_changed",
        resource="POST /api/v1/auth/change-password",
        status="success",
    )
    return {"updated": True}
