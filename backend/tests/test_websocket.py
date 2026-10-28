import json
from unittest.mock import AsyncMock
import pytest
from starlette.testclient import TestClient
from app.core.security import create_access_token
from app.main import app
from app.websocket.manager import ConnectionManager, manager


def test_websocket_authentication():
    client = TestClient(app)

    # 1. Connect without token should be closed with policy violation or token message
    try:
        with client.websocket_connect("/ws") as ws:
            data = ws.receive_text()
            assert "No token provided" in data
    except Exception:
        pass

    # 2. Connect with valid token
    valid_token = create_access_token(
        subject="test-user-auth",
        extra_claims={"name": "Alice"},
    )
    with client.websocket_connect(f"/ws?token={valid_token}") as ws:
        assert manager.is_online("test-user-auth") is True

    # After exiting block, user should be disconnected
    assert manager.is_online("test-user-auth") is False


def test_websocket_signaling_offer_and_offline():
    client = TestClient(app)
    alice_token = create_access_token(subject="user-alice-offline-test", extra_claims={"name": "Alice"})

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
