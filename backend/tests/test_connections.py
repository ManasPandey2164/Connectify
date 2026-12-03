import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_connection_and_request_lifecycle(client: AsyncClient):
    # Register Alice and Bob
    await client.post(
        "/api/register",
        json={"name": "Alice", "email": "alice@example.com", "password": "password123"},
    )
    await client.post(
        "/api/register",
        json={"name": "Bob", "email": "bob@example.com", "password": "password123"},
    )

    # Login Alice
    res_a = await client.post(
        "/api/login",
        json={"email": "alice@example.com", "password": "password123"},
    )
    token_a = res_a.json()["token"]

    # Login Bob
    res_b = await client.post(
        "/api/login",
        json={"email": "bob@example.com", "password": "password123"},
    )
    token_b = res_b.json()["token"]

    # Get Bob's ID
    res_find_bob = await client.post(
        "/api/finduser",
        json={"email": "bob@example.com"},
        cookies={"token": token_a},
    )
    bob_id = res_find_bob.json()["user"]["_id"]

    # Alice sends request to Bob
    res_send = await client.post(
        "/api/request/send",
        json={"contact_id": bob_id},
        cookies={"token": token_a},
    )
    assert res_send.status_code == 200
    assert "Request sent successfully" in res_send.json()["message"]

    # Alice checks outgoing requests
    res_out = await client.get("/api/request/outgoing", cookies={"token": token_a})
    assert res_out.status_code == 200
    out_contacts = res_out.json()["contacts"]
    assert len(out_contacts) == 1
    assert out_contacts[0]["name"] == "Bob"

    # Bob checks incoming requests
    res_in = await client.get("/api/request/incoming", cookies={"token": token_b})
    assert res_in.status_code == 200
    in_contacts = res_in.json()["contacts"]
    assert len(in_contacts) == 1
    assert in_contacts[0]["name"] == "Alice"
    alice_id = in_contacts[0]["id"]

    # Bob accepts Alice's request
    res_accept = await client.post(
        "/api/request/accept",
        json={"contact_id": alice_id},
        cookies={"token": token_b},
    )
    assert res_accept.status_code == 200
    assert "Contact added successfully" in res_accept.json()["message"]

    # Both users should now see each other in contacts
    res_contacts_b = await client.get("/api/getcontacts", cookies={"token": token_b})
    assert res_contacts_b.status_code == 200
    assert any(c["userId"] == alice_id for c in res_contacts_b.json()["contacts"])
    # The public contact contract is intentionally flat: `userId` is the
    # contact user's ID, while `id` is the relationship row ID.
    bob_contact = next(c for c in res_contacts_b.json()["contacts"] if c["userId"] == alice_id)
    assert bob_contact["name"] == "Alice"
    assert "contact" not in bob_contact

    res_contacts_a = await client.get("/api/getcontacts", cookies={"token": token_a})
    assert res_contacts_a.status_code == 200
    assert any(c["userId"] == bob_id for c in res_contacts_a.json()["contacts"])

    # Incoming & outgoing request lists should now be empty
    assert len((await client.get("/api/request/incoming", cookies={"token": token_b})).json()["contacts"]) == 0
    assert len((await client.get("/api/request/outgoing", cookies={"token": token_a})).json()["contacts"]) == 0


@pytest.mark.asyncio
async def test_cancel_and_reject_request(client: AsyncClient):
    # Register Charlie and Dave
    await client.post(
        "/api/register",
        json={"name": "Charlie", "email": "charlie@example.com", "password": "password123"},
    )
    await client.post(
        "/api/register",
        json={"name": "Dave", "email": "dave@example.com", "password": "password123"},
    )

    token_c = (await client.post("/api/login", json={"email": "charlie@example.com", "password": "password123"})).json()["token"]
    token_d = (await client.post("/api/login", json={"email": "dave@example.com", "password": "password123"})).json()["token"]

    dave_id = (await client.post("/api/finduser", json={"email": "dave@example.com"}, cookies={"token": token_c})).json()["user"]["_id"]
    charlie_id = (await client.post("/api/finduser", json={"email": "charlie@example.com"}, cookies={"token": token_d})).json()["user"]["_id"]

    # Charlie sends request to Dave and then cancels it
    await client.post("/api/request/send", json={"contact_id": dave_id}, cookies={"token": token_c})
    res_cancel = await client.post("/api/request/cancle", json={"contact_id": dave_id}, cookies={"token": token_c})
    assert res_cancel.status_code == 200
    assert "Request removed successfully" in res_cancel.json()["message"]

    # Verify no pending requests
    assert len((await client.get("/api/request/incoming", cookies={"token": token_d})).json()["contacts"]) == 0

    # Charlie sends again, Dave rejects
    await client.post("/api/request/send", json={"contact_id": dave_id}, cookies={"token": token_c})
    res_reject = await client.post("/api/request/reject", json={"contact_id": charlie_id}, cookies={"token": token_d})
    assert res_reject.status_code == 200
    assert "Request removed successfully" in res_reject.json()["message"]
