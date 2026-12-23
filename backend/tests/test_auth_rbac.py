"""Comprehensive Authentication & Role-Based Access Control (RBAC) tests."""

import os
from pathlib import Path
from typing import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.api.deps import get_cache_service, get_llm_service, get_report_service
from app.core.config import get_settings
from app.core.security import hash_password
from app.database.connection import get_engine, get_session_factory, init_db, reset_engine
from app.main import app
from app.models.entities import User
from app.services.rbac_service import assign_roles_to_user


@pytest_asyncio.fixture(scope="function")
async def auth_client(tmp_path: Path) -> AsyncGenerator[AsyncClient, None]:
    db_file = tmp_path / "test_rbac.db"
    prev_require_auth = os.environ.get("REQUIRE_AUTH")
    os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{db_file.as_posix()}"
    os.environ["SYNC_DATABASE_URL"] = f"sqlite:///{db_file.as_posix()}"
    os.environ["REQUIRE_AUTH"] = "true"
    os.environ["TRACES_DIR"] = str(tmp_path / "traces")
    os.environ["REPORTS_DIR"] = str(tmp_path / "reports")

    get_settings.cache_clear()
    get_llm_service.cache_clear()
    get_cache_service.cache_clear()
    get_report_service.cache_clear()
    reset_engine()

    cfg = get_settings()
    await init_db(cfg)

    # Seed an admin user directly for RBAC management tests
    factory = get_session_factory(cfg)
    async with factory() as session:
        admin = User(
            email="admin@test.local",
            full_name="Test Admin",
            password_hash=hash_password("AdminPass123!"),
            is_active=True,
        )
        session.add(admin)
        await session.flush()
        await assign_roles_to_user(session, admin.id, ["admin"])
        await session.commit()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client

    engine = get_engine(cfg)
    await engine.dispose()
    reset_engine()
    if prev_require_auth is None:
        os.environ.pop("REQUIRE_AUTH", None)
    else:
        os.environ["REQUIRE_AUTH"] = prev_require_auth
    get_settings.cache_clear()


@pytest.mark.asyncio
async def test_unauthenticated_requests_rejected_401(auth_client: AsyncClient):
    assert (await auth_client.get("/api/v1/health")).status_code == 200
    assert (await auth_client.get("/api/v1/dashboard/metrics")).status_code == 401
    assert (await auth_client.get("/api/v1/admin/users")).status_code == 401
    assert (await auth_client.post("/api/v1/tokens/run", json={})).status_code == 401


@pytest.mark.asyncio
async def test_register_assigns_viewer_and_blocks_privileged_actions(auth_client: AsyncClient):
    reg = await auth_client.post(
        "/api/v1/auth/register",
        json={"email": "viewer@test.local", "password": "ViewerPass123!", "full_name": "Viewer User"},
    )
    assert reg.status_code == 201
    data = reg.json()
    assert data["user"]["roles"] == ["viewer"]
    assert "dashboard:read" in data["user"]["permissions"]
    assert "experiments:run" not in data["user"]["permissions"]

    headers = {"Authorization": f"Bearer {data['access_token']}"}
    # Viewer can read dashboard/agents/reports/settings
    assert (await auth_client.get("/api/v1/dashboard/metrics", headers=headers)).status_code == 200
    assert (await auth_client.get("/api/v1/agents/status", headers=headers)).status_code == 200
    assert (await auth_client.get("/api/v1/reports", headers=headers)).status_code == 200
    assert (await auth_client.get("/api/v1/settings", headers=headers)).status_code == 200

    # Viewer CANNOT run experiments or access admin endpoints
    assert (await auth_client.post("/api/v1/tokens/run", json={}, headers=headers)).status_code == 403
    assert (await auth_client.get("/api/v1/admin/users", headers=headers)).status_code == 403
    assert (await auth_client.get("/api/v1/admin/audit-logs", headers=headers)).status_code == 403


@pytest.mark.asyncio
async def test_admin_rbac_management_engineer_permissions_and_audit_logs(auth_client: AsyncClient):
    # Login as seeded admin
    login = await auth_client.post(
        "/api/v1/auth/login",
        json={"email": "admin@test.local", "password": "AdminPass123!"},
    )
    assert login.status_code == 200
    admin_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    # Admin provisions an engineer
    created = await auth_client.post(
        "/api/v1/admin/users",
        json={
            "email": "eng@test.local",
            "password": "EngineerPass123!",
            "full_name": "Test Engineer",
            "roles": ["engineer"],
        },
        headers=admin_headers,
    )
    assert created.status_code == 201
    eng_id = created.json()["id"]
    assert created.json()["roles"] == ["engineer"]

    # Engineer logs in
    eng_login = await auth_client.post(
        "/api/v1/auth/login",
        json={"email": "eng@test.local", "password": "EngineerPass123!"},
    )
    eng_headers = {"Authorization": f"Bearer {eng_login.json()['access_token']}"}

    # Engineer can run tool calling experiment
    tool_run = await auth_client.post(
        "/api/v1/tools/run",
        json={"goal": "Get the weather in Chennai and convert 250 USD into INR."},
        headers=eng_headers,
    )
    assert tool_run.status_code == 200

    # Engineer CANNOT manage users or read audit logs
    assert (await auth_client.get("/api/v1/admin/users", headers=eng_headers)).status_code == 403
    assert (await auth_client.get("/api/v1/admin/audit-logs", headers=eng_headers)).status_code == 403

    # Admin deactivates engineer -> subsequent request rejected with 403
    deact = await auth_client.patch(
        f"/api/v1/admin/users/{eng_id}/status",
        json={"is_active": False},
        headers=admin_headers,
    )
    assert deact.status_code == 200
    assert (await auth_client.get("/api/v1/dashboard/metrics", headers=eng_headers)).status_code == 403

    # Admin cannot remove own admin role
    admin_id = login.json()["user"]["id"]
    self_demote = await auth_client.patch(
        f"/api/v1/admin/users/{admin_id}/roles",
        json={"roles": ["viewer"]},
        headers=admin_headers,
    )
    assert self_demote.status_code == 400

    # Audit logs captured denied access attempts
    audits = await auth_client.get("/api/v1/admin/audit-logs", headers=admin_headers)
    assert audits.status_code == 200
    actions = {a["action"] for a in audits.json()}
    assert "access_denied" in actions
    assert "admin_create_user" in actions
    assert "admin_update_status" in actions


@pytest.mark.asyncio
async def test_refresh_token_rotation_and_logout_revocation(auth_client: AsyncClient):
    login = await auth_client.post(
        "/api/v1/auth/login",
        json={"email": "admin@test.local", "password": "AdminPass123!"},
    )
    assert login.status_code == 200
    rt1 = login.json()["refresh_token"]

    # Refresh rotates rt1 -> rt2
    ref1 = await auth_client.post("/api/v1/auth/refresh", json={"refresh_token": rt1})
    assert ref1.status_code == 200
    rt2 = ref1.json()["refresh_token"]
    assert rt2 != rt1

    # Reusing revoked rt1 must fail with 401
    reuse = await auth_client.post("/api/v1/auth/refresh", json={"refresh_token": rt1})
    assert reuse.status_code == 401

    # Logout revokes rt2
    out = await auth_client.post("/api/v1/auth/logout", json={"refresh_token": rt2})
    assert out.status_code == 200
    assert out.json()["token_revoked"] is True

    after_logout = await auth_client.post("/api/v1/auth/refresh", json={"refresh_token": rt2})
    assert after_logout.status_code == 401


@pytest.mark.asyncio
async def test_change_password_revokes_refresh_tokens(auth_client: AsyncClient):
    login = await auth_client.post(
        "/api/v1/auth/login",
        json={"email": "admin@test.local", "password": "AdminPass123!"},
    )
    access = login.json()["access_token"]
    rt = login.json()["refresh_token"]

    changed = await auth_client.post(
        "/api/v1/auth/change-password",
        json={"current_password": "AdminPass123!", "new_password": "NewAdminPass456!"},
        headers={"Authorization": f"Bearer {access}"},
    )
    assert changed.status_code == 200

    # Old refresh token revoked
    assert (await auth_client.post("/api/v1/auth/refresh", json={"refresh_token": rt})).status_code == 401
    # Old password rejected, new password accepted
    assert (
        await auth_client.post(
            "/api/v1/auth/login",
            json={"email": "admin@test.local", "password": "AdminPass123!"},
        )
    ).status_code == 401
    assert (
        await auth_client.post(
            "/api/v1/auth/login",
            json={"email": "admin@test.local", "password": "NewAdminPass456!"},
        )
    ).status_code == 200
