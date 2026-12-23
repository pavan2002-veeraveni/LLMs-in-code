"""Admin RBAC management endpoints: users, roles, permissions, and security audit logs."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import AuthenticatedUser, hash_password, require_permission
from app.database.connection import get_db_session
from app.models.entities import AuditLog, Permission, RefreshToken, User
from app.schemas.auth import (
    AdminCreateUserRequest,
    AuditLogResponseItem,
    PermissionItem,
    RoleItem,
    UpdateUserRolesRequest,
    UpdateUserStatusRequest,
    UserProfileResponse,
)
from app.services.rbac_service import (
    assign_roles_to_user,
    build_user_profile,
    list_roles_with_permissions,
    log_audit_event,
)

router = APIRouter(prefix="/admin", tags=["RBAC Administration"])


@router.get("/users", response_model=list[UserProfileResponse])
async def list_users(
    _: AuthenticatedUser = Depends(require_permission("users:manage")),
    session: AsyncSession = Depends(get_db_session),
) -> list[UserProfileResponse]:
    users = (await session.execute(select(User).order_by(User.created_at.asc()))).scalars().all()
    return [UserProfileResponse(**(await build_user_profile(session, u))) for u in users]


@router.post("/users", response_model=UserProfileResponse, status_code=status.HTTP_201_CREATED)
async def create_user_admin(
    payload: AdminCreateUserRequest,
    actor: AuthenticatedUser = Depends(require_permission("users:manage")),
    session: AsyncSession = Depends(get_db_session),
) -> UserProfileResponse:
    email_norm = payload.email.strip().lower()
    existing = (
        await session.execute(select(User).where(User.email == email_norm))
    ).scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    user = User(
        email=email_norm,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        is_active=True,
    )
    session.add(user)
    await session.flush()

    try:
        assigned = await assign_roles_to_user(session, user.id, payload.roles)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    await log_audit_event(
        session=session,
        user_id=actor.id,
        action="admin_create_user",
        resource=f"users/{user.id}",
        status="success",
        details={"email": email_norm, "roles": assigned},
    )
    return UserProfileResponse(**(await build_user_profile(session, user)))


@router.patch("/users/{user_id}/roles", response_model=UserProfileResponse)
async def update_user_roles(
    user_id: UUID,
    payload: UpdateUserRolesRequest,
    actor: AuthenticatedUser = Depends(require_permission("users:manage")),
    session: AsyncSession = Depends(get_db_session),
) -> UserProfileResponse:
    user = await session.get(User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    if actor.id == user_id and "admin" not in [r.lower() for r in payload.roles]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Administrators cannot remove their own admin role.",
        )

    try:
        assigned = await assign_roles_to_user(session, user.id, payload.roles)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    await log_audit_event(
        session=session,
        user_id=actor.id,
        action="admin_update_roles",
        resource=f"users/{user.id}/roles",
        status="success",
        details={"target_email": user.email, "roles": assigned},
    )
    return UserProfileResponse(**(await build_user_profile(session, user)))


@router.patch("/users/{user_id}/status", response_model=UserProfileResponse)
async def update_user_status(
    user_id: UUID,
    payload: UpdateUserStatusRequest,
    actor: AuthenticatedUser = Depends(require_permission("users:manage")),
    session: AsyncSession = Depends(get_db_session),
) -> UserProfileResponse:
    user = await session.get(User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    if actor.id == user_id and not payload.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Administrators cannot deactivate their own account.",
        )

    user.is_active = payload.is_active
    if not payload.is_active:
        tokens = (
            await session.execute(
                select(RefreshToken).where(RefreshToken.user_id == user.id, RefreshToken.revoked == False)  # noqa: E712
            )
        ).scalars().all()
        for t in tokens:
            t.revoked = True

    await log_audit_event(
        session=session,
        user_id=actor.id,
        action="admin_update_status",
        resource=f"users/{user.id}/status",
        status="success",
        details={"target_email": user.email, "is_active": payload.is_active},
    )
    return UserProfileResponse(**(await build_user_profile(session, user)))


@router.get("/roles", response_model=list[RoleItem])
async def list_roles(
    _: AuthenticatedUser = Depends(require_permission("users:manage")),
    session: AsyncSession = Depends(get_db_session),
) -> list[RoleItem]:
    return [RoleItem(**r) for r in await list_roles_with_permissions(session)]


@router.get("/permissions", response_model=list[PermissionItem])
async def list_permissions(
    _: AuthenticatedUser = Depends(require_permission("users:manage")),
    session: AsyncSession = Depends(get_db_session),
) -> list[PermissionItem]:
    perms = (await session.execute(select(Permission).order_by(Permission.code))).scalars().all()
    return [PermissionItem(id=p.id, code=p.code, description=p.description) for p in perms]


@router.get("/audit-logs", response_model=list[AuditLogResponseItem])
async def list_audit_logs(
    limit: int = 100,
    _: AuthenticatedUser = Depends(require_permission("audit:read")),
    session: AsyncSession = Depends(get_db_session),
) -> list[AuditLogResponseItem]:
    capped = max(1, min(limit, 500))
    rows = (
        await session.execute(select(AuditLog).order_by(desc(AuditLog.created_at)).limit(capped))
    ).scalars().all()
    return [
        AuditLogResponseItem(
            id=r.id,
            user_id=r.user_id,
            action=r.action,
            resource=r.resource,
            status=r.status,
            details=r.details,
            created_at=r.created_at,
        )
        for r in rows
    ]
