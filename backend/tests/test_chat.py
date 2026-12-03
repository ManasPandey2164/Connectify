import asyncio
from datetime import datetime, timezone
import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_chat_lifecycle_and_constraints(client: AsyncClient):
    # 1. Register Alice, Bob, and Charlie
    await client.post(
        "/api/register",
        json={"name": "Alice", "email": "alice.chat@example.com", "password": "password123"},
    )
    await client.post(
        "/api/register",
        json={"name": "Bob", "email": "bob.chat@example.com", "password": "password123"},
    )
    await client.post(
        "/api/register",
        json={"name": "Charlie", "email": "charlie.chat@example.com", "password": "password123"},
    )

    # Login Alice & Bob & Charlie
    login_alice = await client.post(
        "/api/login",
        json={"email": "alice.chat@example.com", "password": "password123"},
    )
    alice_token = login_alice.json()["token"]
    alice_id = (await client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {alice_token}"})).json()["user"]["id"]

    login_bob = await client.post(
        "/api/login",
        json={"email": "bob.chat@example.com", "password": "password123"},
    )
    bob_token = login_bob.json()["token"]
    bob_id = (await client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {bob_token}"})).json()["user"]["id"]

    login_charlie = await client.post(
        "/api/login",
        json={"email": "charlie.chat@example.com", "password": "password123"},
    )
    charlie_token = login_charlie.json()["token"]

    # 2. Cannot message non-contact
    res_no_contact = await client.post(
        "/api/v1/conversations",
        json={"contact_id": bob_id},
        headers={"Authorization": f"Bearer {alice_token}"},
    )
    assert res_no_contact.status_code == 403
    assert "non-contact" in res_no_contact.json()["message"]

    # Cannot chat with self
    res_self = await client.post(
        "/api/v1/conversations",
        json={"contact_id": alice_id},
        headers={"Authorization": f"Bearer {alice_token}"},
    )
    assert res_self.status_code == 400

    # 3. Establish contact relationship: Alice requests Bob, Bob accepts
    res_req = await client.post(
        "/api/v1/connections/request",
        json={"contact_id": bob_id},
        headers={"Authorization": f"Bearer {alice_token}"},
    )
    assert res_req.status_code == 200

    res_accept = await client.post(
        "/api/v1/connections/accept",
        json={"contact_id": alice_id},
        headers={"Authorization": f"Bearer {bob_token}"},
    )
    assert res_accept.status_code == 200

    # 4. Create conversation between Alice and Bob
    res_conv = await client.post(
        "/api/v1/conversations",
        json={"contact_id": bob_id},
        headers={"Authorization": f"Bearer {alice_token}"},
    )
    assert res_conv.status_code == 201
    conv_data = res_conv.json()
    conv_id = conv_data["id"]
    assert conv_data["participant"]["id"] == bob_id

    # 5. Prevent duplicate conversations
    res_dup = await client.post(
        "/api/v1/conversations",
        json={"contact_id": alice_id},
        headers={"Authorization": f"Bearer {bob_token}"},
    )
    assert res_dup.status_code == 201
    assert res_dup.json()["id"] == conv_id

    # 6. Alice sends message to Bob
    res_msg1 = await client.post(
        f"/api/v1/conversations/{conv_id}/messages",
        json={"content": "Hey Bob, how are you?"},
        headers={"Authorization": f"Bearer {alice_token}"},
    )
    assert res_msg1.status_code == 201
    msg1_data = res_msg1.json()
    assert msg1_data["content"] == "Hey Bob, how are you?"
    assert msg1_data["sender_id"] == alice_id
    assert msg1_data["is_mine"] is True

    # 7. Non-participant Charlie cannot view or post messages
    res_charlie_view = await client.get(
        f"/api/v1/conversations/{conv_id}/messages",
        headers={"Authorization": f"Bearer {charlie_token}"},
    )
    assert res_charlie_view.status_code == 403

    res_charlie_post = await client.post(
        f"/api/v1/conversations/{conv_id}/messages",
        json={"content": "Impersonator trying to inject"},
        headers={"Authorization": f"Bearer {charlie_token}"},
    )
    assert res_charlie_post.status_code == 403

    # 8. Unread counts & read receipts:
    # Bob checks conversations list
    res_bob_convs = await client.get(
        "/api/v1/conversations",
        headers={"Authorization": f"Bearer {bob_token}"},
    )
    assert res_bob_convs.status_code == 200
    bob_conv = res_bob_convs.json()["conversations"][0]
    assert bob_conv["unread_count"] == 1
    assert bob_conv["last_message"]["content"] == "Hey Bob, how are you?"

    # Bob marks conversation as read
    res_read = await client.patch(
        f"/api/v1/conversations/{conv_id}/read",
        headers={"Authorization": f"Bearer {bob_token}"},
    )
    assert res_read.status_code == 200

    # Bob checks unread count again -> should be 0
    res_bob_convs2 = await client.get(
        "/api/v1/conversations",
        headers={"Authorization": f"Bearer {bob_token}"},
    )
    assert res_bob_convs2.json()["conversations"][0]["unread_count"] == 0

    # 9. Soft-delete message:
    # Bob cannot delete Alice's message
    res_bad_del = await client.delete(
        f"/api/v1/messages/{msg1_data['id']}",
        headers={"Authorization": f"Bearer {bob_token}"},
    )
    assert res_bad_del.status_code == 403

    # Alice deletes her own message
    res_del = await client.delete(
        f"/api/v1/messages/{msg1_data['id']}",
        headers={"Authorization": f"Bearer {alice_token}"},
    )
    assert res_del.status_code == 200
    assert res_del.json()["deleted_at"] is not None

    # Fetch messages again -> content masked as deleted
    res_history = await client.get(
        f"/api/v1/conversations/{conv_id}/messages",
        headers={"Authorization": f"Bearer {bob_token}"},
    )
    assert res_history.status_code == 200
    messages = res_history.json()["messages"]
    assert len(messages) == 1
    assert messages[0]["content"] == "This message was deleted"
    assert messages[0]["deleted_at"] is not None


@pytest.mark.asyncio
async def test_concurrent_conversation_creation(client: AsyncClient):
    # Register User1 and User2
    await client.post(
        "/api/register",
        json={"name": "User1", "email": "u1@example.com", "password": "password123"},
    )
    await client.post(
        "/api/register",
        json={"name": "User2", "email": "u2@example.com", "password": "password123"},
    )

    l1 = await client.post("/api/login", json={"email": "u1@example.com", "password": "password123"})
    l2 = await client.post("/api/login", json={"email": "u2@example.com", "password": "password123"})
    t1 = l1.json()["token"]
    t2 = l2.json()["token"]
    u1_id = (await client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {t1}"})).json()["user"]["id"]
    u2_id = (await client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {t2}"})).json()["user"]["id"]

    # Connect them
    await client.post("/api/v1/connections/request", json={"contact_id": u2_id}, headers={"Authorization": f"Bearer {t1}"})
    await client.post("/api/v1/connections/accept", json={"contact_id": u1_id}, headers={"Authorization": f"Bearer {t2}"})

    # Concurrently attempt to create conversation from both sides
    req1 = client.post("/api/v1/conversations", json={"contact_id": u2_id}, headers={"Authorization": f"Bearer {t1}"})
    req2 = client.post("/api/v1/conversations", json={"contact_id": u1_id}, headers={"Authorization": f"Bearer {t2}"})

    res1, res2 = await asyncio.gather(req1, req2)
    assert res1.status_code == 201
    assert res2.status_code == 201
    assert res1.json()["id"] == res2.json()["id"]


@pytest.mark.asyncio
async def test_message_pagination_stable_ordering(client: AsyncClient):
    # Register and connect two users
    await client.post("/api/register", json={"name": "PagUser1", "email": "pag1@example.com", "password": "password123"})
    await client.post("/api/register", json={"name": "PagUser2", "email": "pag2@example.com", "password": "password123"})

    l1 = await client.post("/api/login", json={"email": "pag1@example.com", "password": "password123"})
    l2 = await client.post("/api/login", json={"email": "pag2@example.com", "password": "password123"})
    t1 = l1.json()["token"]
    t2 = l2.json()["token"]
    u1_id = (await client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {t1}"})).json()["user"]["id"]
    u2_id = (await client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {t2}"})).json()["user"]["id"]

    await client.post("/api/v1/connections/request", json={"contact_id": u2_id}, headers={"Authorization": f"Bearer {t1}"})
    await client.post("/api/v1/connections/accept", json={"contact_id": u1_id}, headers={"Authorization": f"Bearer {t2}"})

    res_conv = await client.post("/api/v1/conversations", json={"contact_id": u2_id}, headers={"Authorization": f"Bearer {t1}"})
    conv_id = res_conv.json()["id"]

    # Send 8 messages
    sent_msgs = []
    for i in range(8):
        res = await client.post(
            f"/api/v1/conversations/{conv_id}/messages",
            json={"content": f"Message {i+1}"},
            headers={"Authorization": f"Bearer {t1}"},
        )
        assert res.status_code == 201
        sent_msgs.append(res.json())

    # Page 1: most recent 4 messages
    res_p1 = await client.get(
        f"/api/v1/conversations/{conv_id}/messages?limit=4",
        headers={"Authorization": f"Bearer {t1}"},
    )
    assert res_p1.status_code == 200
    p1_msgs = res_p1.json()["messages"]
    assert len(p1_msgs) == 4
    # Returned in chronological order
    assert [m["content"] for m in p1_msgs] == ["Message 5", "Message 6", "Message 7", "Message 8"]

    # Page 2: 4 messages preceding Message 5
    oldest_p1_created = p1_msgs[0]["created_at"]
    res_p2 = await client.get(
        f"/api/v1/conversations/{conv_id}/messages?limit=4&before={oldest_p1_created}&before_id={p1_msgs[0]['id']}",
        headers={"Authorization": f"Bearer {t1}"},
    )
    assert res_p2.status_code == 200
    p2_msgs = res_p2.json()["messages"]
    assert len(p2_msgs) == 4
    assert [m["content"] for m in p2_msgs] == ["Message 1", "Message 2", "Message 3", "Message 4"]

    # No duplicate messages between pages
    p1_ids = {m["id"] for m in p1_msgs}
    p2_ids = {m["id"] for m in p2_msgs}
    assert len(p1_ids.intersection(p2_ids)) == 0


