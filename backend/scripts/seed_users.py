"""Idempotently seed demo RBAC users (admin, engineer, viewer) for local verification."""

import asyncio
import os
from pathlib import Path
import sys

from sqlalchemy import select

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings
from app.core.security import hash_password
from app.database.connection import get_session_factory, init_db
from app.models.entities import User
from app.services.rbac_service import assign_roles_to_user, log_audit_event

SEED_ACCOUNTS = [
    (
        os.getenv("SEED_ADMIN_EMAIL", "admin@platform.local"),
        os.getenv("SEED_ADMIN_PASSWORD", "AdminPass123!"),
        "Platform Administrator",
        ["admin"],
    ),
    (
        os.getenv("SEED_ENGINEER_EMAIL", "engineer@platform.local"),
        os.getenv("SEED_ENGINEER_PASSWORD", "EngineerPass123!"),
        "AI Engineer",
        ["engineer"],
    ),
    (
        os.getenv("SEED_VIEWER_EMAIL", "viewer@platform.local"),
        os.getenv("SEED_VIEWER_PASSWORD", "ViewerPass123!"),
        "Stakeholder Viewer",
        ["viewer"],
    ),
]


async def main() -> None:
    settings = get_settings()
    await init_db(settings)
    factory = get_session_factory(settings)

    async with factory() as session:
        for email, password, full_name, roles in SEED_ACCOUNTS:
            email_norm = email.strip().lower()
            user = (
                await session.execute(select(User).where(User.email == email_norm))
            ).scalar_one_or_none()
            if user:
                assigned = await assign_roles_to_user(session, user.id, roles)
                print(f"  [exists] {email_norm} -> roles={assigned}")
                continue
            user = User(
                email=email_norm,
                full_name=full_name,
                password_hash=hash_password(password),
                is_active=True,
            )
            session.add(user)
            await session.flush()
            assigned = await assign_roles_to_user(session, user.id, roles)
            await log_audit_event(
                session=session,
                user_id=user.id,
                action="seed_user_created",
                resource=f"users/{user.id}",
                status="success",
                details={"email": email_norm, "roles": assigned},
            )
            print(f"  [created] {email_norm} -> roles={assigned}")
        await session.commit()
    print("RBAC users seeded successfully.")


if __name__ == "__main__":
    asyncio.run(main())
