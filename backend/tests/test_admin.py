import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.user import User, UserRole


@pytest.mark.asyncio
async def test_admin_rbac_and_protection(client: AsyncClient, db_session: AsyncSession):
    # 1. Unauthenticated request to admin endpoints returns 401
    res_unauth = await client.get("/api/v1/admin/stats")
    assert res_unauth.status_code == 401

    # 2. Register regular user Alice
    await client.post(
        "/api/register",
        json={
            "name": "Alice",
            "email": "alice@example.com",
            "password": "password123",
            "role": "ADMIN",  # Attempt self-promotion via register payload
        },
    )
    login_alice = await client.post(
        "/api/login",
        json={"email": "alice@example.com", "password": "password123"},
    )
    alice_token = login_alice.json()["token"]

    # Verify Alice's role in DB is still USER (self-promotion prevented)
    res_me = await client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {alice_token}"})
    assert res_me.json()["user"]["role"] == "USER"

    # Alice accessing admin endpoint is rejected with 403 Forbidden
    res_alice_admin = await client.get(
        "/api/v1/admin/stats",
        headers={"Authorization": f"Bearer {alice_token}"},
    )
    assert res_alice_admin.status_code == 403
    assert "Forbidden" in res_alice_admin.json()["message"]

    # 3. Register and promote Bob to ADMIN via database
    await client.post(
        "/api/register",
        json={"name": "Bob Admin", "email": "bob.admin@example.com", "password": "password123"},
    )
    res_user = await db_session.execute(select(User).where(User.email == "bob.admin@example.com"))
    bob = res_user.scalar_one()
    bob.role = UserRole.ADMIN.value
    await db_session.commit()

    # Login as Bob
    login_bob = await client.post(
        "/api/login",
        json={"email": "bob.admin@example.com", "password": "password123"},
    )
    bob_token = login_bob.json()["token"]

    # Bob can access admin stats
    res_stats = await client.get(
        "/api/v1/admin/stats",
        headers={"Authorization": f"Bearer {bob_token}"},
    )
    assert res_stats.status_code == 200
    stats = res_stats.json()
    assert stats["total_users"] >= 2
    assert stats["active_users"] >= 2

    # Bob can list users
    res_users = await client.get(
        "/api/v1/admin/users",
        headers={"Authorization": f"Bearer {bob_token}"},
    )
    assert res_users.status_code == 200
    assert len(res_users.json()["users"]) >= 2

    # Bob can view system overview
    res_overview = await client.get(
        "/api/v1/admin/overview",
        headers={"Authorization": f"Bearer {bob_token}"},
    )
    assert res_overview.status_code == 200
    assert res_overview.json()["status"] == "Healthy"


@pytest.mark.asyncio
async def test_admin_user_deactivation_and_audit(client: AsyncClient, db_session: AsyncSession):
    # Register Regular User Charlie & Admin Dave
    await client.post(
        "/api/register",
        json={"name": "Charlie", "email": "charlie@example.com", "password": "password123"},
    )
    await client.post(
        "/api/register",
        json={"name": "Dave Admin", "email": "dave@example.com", "password": "password123"},
    )

    # Promote Dave
    res_user = await db_session.execute(select(User).where(User.email == "dave@example.com"))
    dave = res_user.scalar_one()
    dave.role = UserRole.ADMIN.value
    await db_session.commit()

    # Fetch Charlie ID
    res_charlie = await db_session.execute(select(User).where(User.email == "charlie@example.com"))
    charlie = res_charlie.scalar_one()
    charlie_id = charlie.id

    # Login Dave
    login_dave = await client.post(
        "/api/login",
        json={"email": "dave@example.com", "password": "password123"},
    )
    dave_token = login_dave.json()["token"]

    # Login Charlie
    login_charlie = await client.post(
        "/api/login",
        json={"email": "charlie@example.com", "password": "password123"},
    )
    charlie_token = login_charlie.json()["token"]

    # Charlie can initially fetch /api/v1/users/me
    res_charlie_me = await client.get(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {charlie_token}"},
    )
    assert res_charlie_me.status_code == 200

    # Dave deactivates Charlie
    res_deact = await client.patch(
        f"/api/v1/admin/users/{charlie_id}/status",
        json={"is_active": False},
        headers={"Authorization": f"Bearer {dave_token}"},
    )
    assert res_deact.status_code == 200
    assert res_deact.json()["is_active"] is False

    # Charlie is now inactive and cannot make authenticated requests
    res_charlie_blocked = await client.get(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {charlie_token}"},
    )
    assert res_charlie_blocked.status_code == 401

    # Charlie cannot log in
    res_charlie_relogin = await client.post(
        "/api/login",
        json={"email": "charlie@example.com", "password": "password123"},
    )
    # Login sets cookie but upon /users/me verification, inactive user is rejected
    charlie_new_token = res_charlie_relogin.json().get("token")
    if charlie_new_token:
        res_check = await client.get(
            "/api/v1/users/me",
            headers={"Authorization": f"Bearer {charlie_new_token}"},
        )
        assert res_check.status_code == 401

    # Dave views admin activity log
    res_act = await client.get(
        "/api/v1/admin/activity",
        headers={"Authorization": f"Bearer {dave_token}"},
    )
    assert res_act.status_code == 200
    logs = res_act.json()["logs"]
    assert len(logs) >= 1
    assert logs[0]["action"] == "DEACTIVATE_USER"
    assert logs[0]["target_user_id"] == charlie_id

    # Self-deactivation prevention
    res_self_deact = await client.patch(
        f"/api/v1/admin/users/{dave.id}/status",
        json={"is_active": False},
        headers={"Authorization": f"Bearer {dave_token}"},
    )
    assert res_self_deact.status_code == 400
    assert "cannot deactivate" in res_self_deact.json()["message"].lower()


@pytest.mark.asyncio
async def test_last_active_administrator_protection(client: AsyncClient, db_session: AsyncSession):
    # Register SuperAdmin and HelperAdmin
    await client.post(
        "/api/register",
        json={"name": "Admin1", "email": "admin1@example.com", "password": "password123"},
    )
    await client.post(
        "/api/register",
        json={"name": "Admin2", "email": "admin2@example.com", "password": "password123"},
    )

    # Promote both to ADMIN
    res1 = await db_session.execute(select(User).where(User.email == "admin1@example.com"))
    admin1 = res1.scalar_one()
    admin1.role = UserRole.ADMIN.value

    res2 = await db_session.execute(select(User).where(User.email == "admin2@example.com"))
    admin2 = res2.scalar_one()
    admin2.role = UserRole.ADMIN.value
    await db_session.commit()

    # Login Admin1
    l1 = await client.post("/api/login", json={"email": "admin1@example.com", "password": "password123"})
    token1 = l1.json()["token"]

    # Demote Admin2 -> succeeds because Admin1 is still an active admin
    res_demote2 = await client.patch(
        f"/api/v1/admin/users/{admin2.id}/role",
        json={"role": "USER"},
        headers={"Authorization": f"Bearer {token1}"},
    )
    assert res_demote2.status_code == 200

    # Now Admin1 is the ONLY active admin in the system!
    # Demoting Admin1 must be rejected
    res_demote1 = await client.patch(
        f"/api/v1/admin/users/{admin1.id}/role",
        json={"role": "USER"},
        headers={"Authorization": f"Bearer {token1}"},
    )
    assert res_demote1.status_code == 400
    assert "last active administrator" in res_demote1.json()["message"].lower() or "cannot demote" in res_demote1.json()["message"].lower()

    # Deactivating Admin1 must be rejected
    res_deact1 = await client.patch(
        f"/api/v1/admin/users/{admin1.id}/status",
        json={"is_active": False},
        headers={"Authorization": f"Bearer {token1}"},
    )
    assert res_deact1.status_code == 400
    assert "last active administrator" in res_deact1.json()["message"].lower() or "cannot deactivate" in res_deact1.json()["message"].lower()


@pytest.mark.asyncio
async def test_admin_system_overview_metrics(client: AsyncClient, db_session: AsyncSession):
    # Register and promote an admin
    await client.post(
        "/api/register",
        json={"name": "MetricAdmin", "email": "metric.admin@example.com", "password": "password123"},
    )
    res = await db_session.execute(select(User).where(User.email == "metric.admin@example.com"))
    adm = res.scalar_one()
    adm.role = UserRole.ADMIN.value
    await db_session.commit()

    l = await client.post("/api/login", json={"email": "metric.admin@example.com", "password": "password123"})
    token = l.json()["token"]

    res_ov = await client.get("/api/v1/admin/overview", headers={"Authorization": f"Bearer {token}"})
    assert res_ov.status_code == 200
    ov = res_ov.json()
    assert ov["status"] == "Healthy"
    assert ov["database_connected"] is True
    assert "uptime_seconds" in ov
    assert ov["uptime_seconds"] >= 0.0
    assert ov["database_driver"] != ""
    assert ov["active_users"] >= 1


