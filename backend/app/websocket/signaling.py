import json
from typing import Optional
from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect, status
from app.core.config import settings
from app.core.security import decode_token
from app.websocket.manager import manager

router = APIRouter(tags=["websocket"])


def extract_token_from_websocket(websocket: WebSocket, token_query: Optional[str] = None) -> Optional[str]:
    """Extract auth token from cookies, headers, or query parameter."""
    if token_query:
        return token_query

    # Check cookies
    cookie_header = websocket.headers.get("cookie")
    if cookie_header:
        cookies = dict(
            item.strip().split("=", 1)
            for item in cookie_header.split(";")
            if "=" in item
        )
        if settings.COOKIE_NAME in cookies:
            return cookies[settings.COOKIE_NAME]

    # Check authorization header
    auth_header = websocket.headers.get("authorization")
    if auth_header and auth_header.startswith("Bearer "):
        return auth_header.split(" ")[1].strip()

    return None


@router.websocket("/ws")
@router.websocket("/")
async def websocket_signaling_endpoint(
    websocket: WebSocket,
    token: Optional[str] = Query(default=None),
):
    extracted_token = extract_token_from_websocket(websocket, token)
    if not extracted_token:
        await websocket.accept()
        await websocket.send_text("No token provided")
        await websocket.close(code=1008, reason="No token provided")
        return

    payload = decode_token(extracted_token)
    if not payload:
        await websocket.accept()
        await websocket.send_text("Invalid token, Unauthorized")
        await websocket.close(code=1008, reason="Invalid token")
        return

    user_id = str(payload.get("sub") or payload.get("id"))
    user_name = payload.get("name", "User")

    await manager.connect(user_id, websocket)

    try:
        while True:
            raw_data = await websocket.receive_text()
            try:
                data = json.loads(raw_data)
            except json.JSONDecodeError:
                await websocket.send_text(
                    json.dumps({"type": "error", "message": "Invalid JSON format"})
                )
                continue

            msg_type = data.get("type")
            target_user_id = data.get("userId")

            if not msg_type:
                continue

            # 1. WebRTC Offer
            if msg_type == "offer":
                offer = data.get("offer")
                caller_name = data.get("name") or user_name
                sent = await manager.send_json(
                    target_user_id,
                    {
                        "type": "offer",
                        "offer": offer,
                        "userId": user_id,  # Caller ID derived securely from verified token
                        "name": caller_name,
                    },
                )
                if not sent:
                    await websocket.send_text(
                        json.dumps(
                            {
                                "type": "call-rejected",
                                "message": "User is offline",
                                "userId": user_id,
                            }
                        )
                    )

            # 2. WebRTC Answer
            elif msg_type == "answer":
                answer = data.get("answer")
                await manager.send_json(
                    target_user_id,
                    {
                        "type": "answer",
                        "answer": answer,
                        "userId": user_id,
                    },
                )

            # 3. WebRTC ICE Candidate
            elif msg_type == "ICEcandidate":
                candidate = data.get("candidate")
                await manager.send_json(
                    target_user_id,
                    {
                        "type": "ICEcandidate",
                        "candidate": candidate,
                        "userId": user_id,
                    },
                )

            # 4. Call Rejected
            elif msg_type == "call-rejected":
                await manager.send_json(
                    target_user_id,
                    {
                        "type": "call-rejected",
                        "userId": user_id,
                        "message": data.get("message", "Call rejected"),
                    },
                )

            # 5. Call Ended
            elif msg_type == "call-ended":
                await manager.send_json(
                    target_user_id,
                    {
                        "type": "call-ended",
                        "userId": user_id,
                    },
                )

    except WebSocketDisconnect:
        manager.disconnect(user_id, websocket)
    except Exception as e:
        manager.disconnect(user_id, websocket)
