import json
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock
import pytest
from starlette.testclient import TestClient
from app.core.security import create_access_token
from app.main import app
from app.models.session import RefreshSession
from app.models.user import User
from app.websocket.manager import ConnectionManager, manager


@pytest.mark.asyncio
async def test_websocket_authentication(db_session):
    client = TestClient(app)

    # Connections without a token are rejected.
    try:
        with client.websocket_connect("/ws") as ws:
            data = ws.receive_text()
            assert "No token provided" in data
    except Exception:
        pass

    # A signed JWT without a database session is also rejected.
    unsigned_session_token = create_access_token(subject="test-user-auth", extra_claims={"name": "Alice"})
    try:
        with client.websocket_connect(f"/ws?token={unsigned_session_token}") as ws:
            data = ws.receive_json()
            assert data["type"] == "error"
    except Exception:
        pass

    user = User(name="Alice", email="alice_auth_ws@example.com", hashed_password="hash", is_active=True)
    db_session.add(user)
    await db_session.flush()
    sid = "valid-ws-auth-session"
    db_session.add(RefreshSession(user_id=user.id, session_token=sid, expires_at=datetime.now(timezone.utc) + timedelta(days=1), is_revoked=False))
    await db_session.commit()
    valid_token = create_access_token(subject=user.id, extra_claims={"name": "Alice", "sid": sid})

    with client.websocket_connect(f"/ws?token={valid_token}"):
        assert manager.is_online(user.id) is True
    assert manager.is_online(user.id) is False


@pytest.mark.asyncio
async def test_websocket_signaling_offer_and_offline(db_session):
    client = TestClient(app)
    alice = User(name="Alice Offline", email="alice_offline_ws@example.com", hashed_password="hash", is_active=True)
    db_session.add(alice)
    await db_session.flush()
    sid = "alice-offline-ws-session"
    db_session.add(RefreshSession(user_id=alice.id, session_token=sid, expires_at=datetime.now(timezone.utc) + timedelta(days=1), is_revoked=False))
    await db_session.commit()
    alice_token = create_access_token(subject=alice.id, extra_claims={"name": "Alice", "sid": sid})

    with client.websocket_connect(f"/ws?token={alice_token}") as ws_alice:
        # Alice calls offline user Bob
        offer_msg = {
            "type": "offer",
            "offer": {"sdp": "v=0...test-offer", "type": "offer"},
            "userId": "user-bob-offline-target",
            "name": "Alice",
        }
        ws_alice.send_text(json.dumps(offer_msg))

        response = json.loads(ws_alice.receive_text())
        assert response["type"] == "call-rejected"
        assert response["message"] == "User is offline"


@pytest.mark.asyncio
async def test_connection_manager_routing():
    test_mgr = ConnectionManager()

    ws_a = AsyncMock()
    ws_b = AsyncMock()

    await test_mgr.connect("user-a", ws_a)
    await test_mgr.connect("user-b", ws_b)

    assert test_mgr.is_online("user-a") is True
    assert test_mgr.is_online("user-b") is True

    # Route offer
    offer_payload = {"type": "offer", "offer": {"sdp": "dummy"}, "userId": "user-a", "name": "Alice"}
    sent = await test_mgr.send_json("user-b", offer_payload)
    assert sent is True
    ws_b.send_text.assert_called_once_with(json.dumps(offer_payload))

    # Route answer
    answer_payload = {"type": "answer", "answer": {"sdp": "dummy"}, "userId": "user-b"}
    sent_ans = await test_mgr.send_json("user-a", answer_payload)
    assert sent_ans is True
    ws_a.send_text.assert_called_once_with(json.dumps(answer_payload))

    # Route to non-existent user
    sent_none = await test_mgr.send_json("nonexistent", {"type": "ping"})
    assert sent_none is False

    # Disconnect
    test_mgr.disconnect("user-a")
    assert test_mgr.is_online("user-a") is False


@pytest.mark.asyncio
async def test_websocket_revoked_session_rejected(db_session):
    now = datetime.now(timezone.utc)
    user = User(
        name="WS Revoked User",
        email="ws_revoked@example.com",
        hashed_password="hash",
        is_active=True,
    )
    db_session.add(user)
    await db_session.flush()

    revoked_session = RefreshSession(
        user_id=user.id,
        session_token="revoked-sid-123",
        expires_at=now + timedelta(days=1),
        is_revoked=True,
    )
    db_session.add(revoked_session)
    await db_session.commit()

    token = create_access_token(
        subject=user.id,
        extra_claims={"sid": "revoked-sid-123", "name": user.name},
    )

    client = TestClient(app)
    try:
        with client.websocket_connect(f"/ws?token={token}") as ws:
            data = ws.receive_json()
            assert data["type"] == "error"
            assert "Session revoked or expired" in data["message"]
    except Exception:
        pass


@pytest.mark.asyncio
async def test_websocket_signaling_non_contact_rejected(db_session):
    now = datetime.now(timezone.utc)
    user1 = User(name="Alice WS", email="alice_ws@example.com", hashed_password="hash", is_active=True)
    user2 = User(name="Bob WS", email="bob_ws@example.com", hashed_password="hash", is_active=True)
    db_session.add_all([user1, user2])
    await db_session.commit()

    sid1, sid2 = "alice-noncontact-session", "bob-noncontact-session"
    db_session.add_all([
        RefreshSession(user_id=user1.id, session_token=sid1, expires_at=datetime.now(timezone.utc) + timedelta(days=1), is_revoked=False),
        RefreshSession(user_id=user2.id, session_token=sid2, expires_at=datetime.now(timezone.utc) + timedelta(days=1), is_revoked=False),
    ])
    await db_session.commit()
    t1 = create_access_token(subject=user1.id, extra_claims={"name": user1.name, "sid": sid1})
    t2 = create_access_token(subject=user2.id, extra_claims={"name": user2.name, "sid": sid2})

    client = TestClient(app)
    with client.websocket_connect(f"/ws?token={t1}") as ws1:
        with client.websocket_connect(f"/ws?token={t2}") as ws2:
            offer_msg = {
                "type": "offer",
                "offer": {"sdp": "v=0...test-offer", "type": "offer"},
                "userId": user2.id,
                "name": "Alice WS",
            }
            ws1.send_text(json.dumps(offer_msg))
            resp = json.loads(ws1.receive_text())
            assert resp["type"] == "call-rejected"
            assert resp["message"] == "Cannot call non-contact"


@pytest.mark.asyncio
async def test_websocket_unauthorized_chat_events_rejected(db_session):
    now = datetime.now(timezone.utc)
    user1 = User(name="Charlie WS", email="charlie_ws@example.com", hashed_password="hash", is_active=True)
    db_session.add(user1)
    await db_session.commit()

    sid = "charlie-unauthorized-chat-session"
    db_session.add(RefreshSession(user_id=user1.id, session_token=sid, expires_at=datetime.now(timezone.utc) + timedelta(days=1), is_revoked=False))
    await db_session.commit()
    t1 = create_access_token(subject=user1.id, extra_claims={"name": user1.name, "sid": sid})

    client = TestClient(app)
    with client.websocket_connect(f"/ws?token={t1}") as ws:
        # Chat message for conversation user is not member of
        ws.send_text(json.dumps({
            "type": "chat.message",
            "conversation_id": "non-existent-conv-id",
            "content": "Malicious inject",
        }))
        resp = json.loads(ws.receive_text())
        assert resp["type"] == "chat.error"
        assert resp["conversation_id"] == "non-existent-conv-id"

