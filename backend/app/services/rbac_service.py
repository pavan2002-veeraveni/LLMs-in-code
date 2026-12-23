"""RBAC seeding, role/permission resolution, user management, and security audit logging."""

from typing import Any, Optional
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.base import utc_now
from app.models.entities import (
    AuditLog,
    Permission,
    Role,
    RolePermission,
    User,
    UserRole,
)

PERMISSION_DEFINITIONS: dict[str, str] = {
    "dashboard:read": "View aggregated dashboard metrics and recent runs.",
    "experiments:read": "View experiment configurations, results, and tool traces.",
    "experiments:run": "Execute LLM engineering experiments and upload context documents.",
    "agents:monitor": "View agent run status and execution logs.",
    "agents:cancel": "Cancel active agent experiment runs.",
    "reports:read": "Browse generated CSV and JSON reports.",
    "reports:download": "Download generated report artifacts.",
    "settings:read": "Inspect read-only runtime settings and health checks.",
    "settings:write": "Modify platform configuration settings.",
    "users:manage": "Create users, toggle account status, and assign RBAC roles.",
    "audit:read": "Inspect security and authorization audit logs.",
}

ROLE_DEFINITIONS: dict[str, tuple[str, list[str]]] = {
    "admin": (
        "Full platform administrator with user, role, audit, and experiment control.",
        list(PERMISSION_DEFINITIONS.keys()),
    ),
    "engineer": (
        "AI/ML engineer who can run experiments, monitor/cancel agents, and download reports.",
        [
            "dashboard:read",
            "experiments:read",
            "experiments:run",
            "agents:monitor",
            "agents:cancel",
            "reports:read",
            "reports:download",
            "settings:read",
        ],
    ),
    "viewer": (
        "Read-only stakeholder who can inspect dashboards, results, agents, and reports.",
        [
            "dashboard:read",
            "experiments:read",
            "agents:monitor",
            "reports:read",
            "reports:download",
            "settings:read",
        ],
    ),
}


async def seed_rbac(session: AsyncSession) -> None:
    """Idempotently seed canonical permissions, roles, and role-permission mappings."""
    existing_perms = {
        p.code: p for p in (await session.execute(select(Permission))).scalars().all()
    }
    for code, desc in PERMISSION_DEFINITIONS.items():
        if code not in existing_perms:
            perm = Permission(code=code, description=desc)
            session.add(perm)
            await session.flush()
            existing_perms[code] = perm

    existing_roles = {
        r.name: r for r in (await session.execute(select(Role))).scalars().all()
    }
    for role_name, (desc, perm_codes) in ROLE_DEFINITIONS.items():
        role = existing_roles.get(role_name)
        if not role:
            role = Role(name=role_name, description=desc)
            session.add(role)
            await session.flush()
            existing_roles[role_name] = role

        current_rp = set(
            (
                await session.execute(
                    select(RolePermission.permission_id).where(RolePermission.role_id == role.id)
                )
            )
            .scalars()
            .all()
        )
        for p_code in perm_codes:
            perm_id = existing_perms[p_code].id
            if perm_id not in current_rp:
                session.add(RolePermission(role_id=role.id, permission_id=perm_id))
    await session.flush()


async def get_user_roles_and_permissions(
    session: AsyncSession, user_id: UUID
) -> tuple[list[str], list[str]]:
    """Resolve sorted active role names and effective permission codes for a user."""
    role_rows = (
        await session.execute(
            select(Role.name, Role.id)
            .join(UserRole, UserRole.role_id == Role.id)
            .where(UserRole.user_id == user_id)
        )
    ).all()
    role_names = sorted({r[0] for r in role_rows})
    role_ids = [r[1] for r in role_rows]

    if not role_ids:
        return [], []

    perm_codes = (
        await session.execute(
            select(Permission.code)
            .join(RolePermission, RolePermission.permission_id == Permission.id)
            .where(RolePermission.role_id.in_(role_ids))
        )
    ).scalars().all()
    return role_names, sorted(set(perm_codes))


async def assign_roles_to_user(
    session: AsyncSession, user_id: UUID, role_names: list[str]
) -> list[str]:
    """Replace a user's roles with the validated role_names list."""
    unique_names = sorted({n.strip().lower() for n in role_names if n.strip()})
    roles = (
        await session.execute(select(Role).where(Role.name.in_(unique_names)))
    ).scalars().all()
    found_names = {r.name for r in roles}
    missing = set(unique_names) - found_names
    if missing:
        raise ValueError(f"Unknown roles: {', '.join(sorted(missing))}")

    await session.execute(delete(UserRole).where(UserRole.user_id == user_id))
    for role in roles:
        session.add(UserRole(user_id=user_id, role_id=role.id))
    await session.flush()
    return sorted(found_names)


async def log_audit_event(
    session: AsyncSession,
    action: str,
    resource: str,
    status: str,
    user_id: Optional[UUID] = None,
    details: Optional[dict[str, Any]] = None,
) -> AuditLog:
    """Persist an authentication or authorization audit event."""
    entry = AuditLog(
        user_id=user_id,
        action=action,
        resource=resource,
        status=status,
        details=details or {},
        created_at=utc_now(),
    )
    session.add(entry)
    await session.flush()
    return entry


async def list_roles_with_permissions(session: AsyncSession) -> list[dict[str, Any]]:
    roles = (await session.execute(select(Role).order_by(Role.name))).scalars().all()
    output: list[dict[str, Any]] = []
    for role in roles:
        perms = (
            await session.execute(
                select(Permission.code)
                .join(RolePermission, RolePermission.permission_id == Permission.id)
                .where(RolePermission.role_id == role.id)
                .order_by(Permission.code)
            )
        ).scalars().all()
        output.append(
            {
                "id": role.id,
                "name": role.name,
                "description": role.description,
                "permissions": list(perms),
            }
        )
    return output


async def build_user_profile(session: AsyncSession, user: User) -> dict[str, Any]:
    roles, perms = await get_user_roles_and_permissions(session, user.id)
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "is_active": user.is_active,
        "roles": roles,
        "permissions": perms,
        "created_at": user.created_at,
    }
