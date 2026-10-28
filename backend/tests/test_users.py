import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_user_endpoints(client: AsyncClient):
    # 1. Unauthorized getuserdetails
    res_unauth = await client.get("/api/getuserdetails")
    assert res_unauth.status_code == 401

    # 2. Register two users
    await client.post(
        "/api/register",
        json={"name": "Alice", "email": "alice@example.com", "password": "password123"},
    )
    await client.post(
        "/api/register",
        json={"name": "Bob", "email": "bob@example.com", "password": "password123"},
    )

    # 3. Login Alice
    res_login = await client.post(
        "/api/login",
        json={"email": "alice@example.com", "password": "password123"},
    )
    token = res_login.json()["token"]

    # 4. Get current user profile (tests both legacy /api/getuserdetails and /api/v1/users/me)
    res_me_legacy = await client.get(
        "/api/getuserdetails",
        cookies={"token": token},
    )
    assert res_me_legacy.status_code == 200
    user_data = res_me_legacy.json()["user"]
    assert user_data["name"] == "Alice"
    assert user_data["email"] == "alice@example.com"
    assert user_data["_id"] is not None

    res_me_v1 = await client.get(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert res_me_v1.status_code == 200
    assert res_me_v1.json()["user"]["email"] == "alice@example.com"

    # 5. Find user by email
    res_find = await client.post(
        "/api/finduser",
        json={"email": "bob@example.com"},
        cookies={"token": token},
    )
    assert res_find.status_code == 200
    bob_data = res_find.json()["user"]
    assert bob_data["name"] == "Bob"
    assert bob_data["email"] == "bob@example.com"

    # 6. Find nonexistent user
    res_find_none = await client.post(
        "/api/finduser",
        json={"email": "notfound@example.com"},
        cookies={"token": token},
    )
    assert res_find_none.status_code == 404
