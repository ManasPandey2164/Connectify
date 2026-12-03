import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
import bcrypt
from app.core.security import hash_password, verify_password, needs_rehash
from app.models.user import User


@pytest.mark.asyncio
async def test_password_hashing_argon2_and_bcrypt():
    plain = "SuperSecret123!"
    
    # 1. Test Argon2id hashing
    argon_hash = hash_password(plain)
    assert argon_hash.startswith("$argon2id$")
    assert verify_password(plain, argon_hash) is True
    assert verify_password("WrongPassword", argon_hash) is False
    assert needs_rehash(argon_hash) is False

    # 2. Test legacy bcrypt backward compatibility
    bcrypt_salt = bcrypt.gensalt(10)
    bcrypt_hash = bcrypt.hashpw(plain.encode("utf-8"), bcrypt_salt).decode("utf-8")
    assert verify_password(plain, bcrypt_hash) is True
    assert verify_password("WrongPassword", bcrypt_hash) is False
    assert needs_rehash(bcrypt_hash) is True


@pytest.mark.asyncio
async def test_register_and_login_flow(client: AsyncClient):
    # Register new user
    reg_payload = {
        "name": "Alice Wonderland",
        "email": "alice@example.com",
        "password": "password123",
    }
    res = await client.post("/api/register", json=reg_payload)
    assert res.status_code == 201
    assert "User created successfully" in res.text

    # Duplicate registration should return 400
    res_dup = await client.post("/api/register", json=reg_payload)
    assert res_dup.status_code == 400
    assert "already exists" in res_dup.json()["message"]

    # Login with valid credentials
    login_payload = {
        "email": "alice@example.com",
        "password": "password123",
    }
    res_login = await client.post("/api/login", json=login_payload)
    assert res_login.status_code == 200
    data = res_login.json()
    assert data["message"] == "Login successful"
    assert "token" in data
    assert "token" in res_login.cookies

    # Login with invalid password
    res_bad_pw = await client.post(
        "/api/login",
        json={"email": "alice@example.com", "password": "wrongpassword"},
    )
    assert res_bad_pw.status_code == 401
    assert "Invalid password" in res_bad_pw.json()["message"]

    # Login with nonexistent email
    res_bad_email = await client.post(
        "/api/login",
        json={"email": "nobody@example.com", "password": "password123"},
    )
    assert res_bad_email.status_code == 401
    assert "User does not exist" in res_bad_email.json()["message"]


@pytest.mark.asyncio
async def test_logout(client: AsyncClient):
    # Register & Login
    await client.post(
        "/api/register",
        json={"name": "Bob", "email": "bob@example.com", "password": "password123"},
    )
    res_login = await client.post(
        "/api/login",
        json={"email": "bob@example.com", "password": "password123"},
    )
    token = res_login.json()["token"]

    # Authenticated endpoint succeeds before logout
    res_me = await client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {token}"})
    assert res_me.status_code == 200

    # Logout with Authorization header or cookie
    res_logout = await client.post("/api/logout", headers={"Authorization": f"Bearer {token}"})
    assert res_logout.status_code == 200
    assert "Logout successful" in res_logout.json()["message"]

    # Request after logout with revoked token is rejected with 401
    res_me_revoked = await client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {token}"})
    assert res_me_revoked.status_code == 401
    assert "revoked" in res_me_revoked.json()["message"].lower() or "unauthorized" in res_me_revoked.json()["message"].lower()


@pytest.mark.asyncio
async def test_deactivated_user_cannot_access_endpoints(client: AsyncClient, db_session: AsyncSession):
    # Register & Login Dan
    await client.post(
        "/api/register",
        json={"name": "Dan", "email": "dan@example.com", "password": "password123"},
    )
    res_login = await client.post(
        "/api/login",
        json={"email": "dan@example.com", "password": "password123"},
    )
    dan_token = res_login.json()["token"]

    # Dan can access endpoints when active
    res_ok = await client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {dan_token}"})
    assert res_ok.status_code == 200

    # Deactivate Dan in database
    from sqlalchemy import select
    res_user = await db_session.execute(select(User).where(User.email == "dan@example.com"))
    dan = res_user.scalar_one()
    dan.is_active = False
    await db_session.commit()

    # Authenticated requests now rejected with 401
    res_blocked = await client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {dan_token}"})
    assert res_blocked.status_code == 401
    assert "inactive" in res_blocked.json()["message"].lower()


@pytest.mark.asyncio
async def test_refresh_token_reuse_rejected(client: AsyncClient, db_session: AsyncSession):
    from sqlalchemy import select
    from app.models.session import RefreshSession

    # Register & Login
    await client.post(
        "/api/register",
        json={"name": "Eva", "email": "eva@example.com", "password": "password123"},
    )
    res_login = await client.post(
        "/api/login",
        json={"email": "eva@example.com", "password": "password123"},
    )
    eva_token = res_login.json()["token"]

    # Look up session token in DB
    from app.core.security import decode_token_unverified
    payload = decode_token_unverified(eva_token)
    sid = payload["sid"]

    # Refresh token using sid
    res_ref = await client.post("/api/v1/auth/refresh", json={"refresh_token": sid})
    assert res_ref.status_code == 200
    new_token = res_ref.json()["access_token"]
    assert new_token != eva_token

    # Attempting to reuse the revoked old refresh token fails with 401
    res_reuse = await client.post("/api/v1/auth/refresh", json={"refresh_token": sid})
    assert res_reuse.status_code == 401
    assert "revoked" in res_reuse.json()["message"].lower()

    # The new token works
    res_new_me = await client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {new_token}"})
    assert res_new_me.status_code == 200



@pytest.mark.asyncio
async def test_access_token_without_database_session_is_rejected(client: AsyncClient):
    from app.core.security import create_access_token

    await client.post(
        "/api/register",
        json={"name": "Sessionless", "email": "sessionless@example.com", "password": "password123"},
    )
    token = create_access_token(subject="sessionless-user", extra_claims={"name": "Sessionless"})
    response = await client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401
    assert "session" in response.json()["message"].lower()
