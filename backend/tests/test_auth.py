import pytest
from httpx import AsyncClient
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
    assert "token" in res_login.cookies

    # Logout
    res_logout = await client.post("/api/logout")
    assert res_logout.status_code == 200
    assert "Logout successful" in res_logout.json()["message"]
