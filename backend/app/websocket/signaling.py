import json
import logging
from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect
from app.core.config import settings
from app.core.security import decode_token
from app.db import session as db_session_module
from app.repositories.chat_repository import ChatRepository
from app.repositories.connection_repository import ConnectionRepository
from app.repositories.session_repository import SessionRepository
from app.repositories.user_repository import UserRepository
from app.services.chat_service import ChatService
from app.websocket.manager import manager

router = APIRouter(tags=["websocket"])
logger = logging.getLogger(__name__)


def extract_token_from_websocket(websocket: WebSocket, token_query: Optional[str] = None) -> Optional[str]:
    """Extract auth token from query parameter, headers, or cookies."""
    if token_query:
        return token_query

    # Check authorization header
    auth_header = websocket.headers.get("authorization")
    if auth_header:
        scheme, _, credentials = auth_header.partition(" ")
        if scheme.lower() == "bearer" and credentials.strip():
            return credentials.strip()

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
    if not payload or payload.get("type") != "access":
        await websocket.accept()
        await websocket.send_text("Invalid token, Unauthorized")
        await websocket.close(code=1008, reason="Invalid token")
        return

    subject = payload.get("sub") or payload.get("id")
    if not subject:
        await websocket.accept()
        await websocket.send_text(json.dumps({"type": "error", "message": "Invalid token subject"}))
        await websocket.close(code=1008, reason="Invalid token subject")
        return
    user_id = str(subject)
    user_name = payload.get("name", "User")
    sid = payload.get("sid")

    # Require every WebSocket JWT to map to an active database session.
    if not sid:
        await websocket.accept()
        await websocket.send_text(json.dumps({"type": "error", "message": "Session missing or expired"}))
        await websocket.close(code=1008, reason="Session missing")
        return

    async with db_session_module.AsyncSessionLocal() as db_session:
        sess_repo = SessionRepository(db_session)
        db_sess = await sess_repo.get_session(str(sid))
        if not db_sess or db_sess.user_id != user_id or db_sess.is_revoked:
            await websocket.accept()
            await websocket.send_text(json.dumps({"type": "error", "message": "Session revoked or expired"}))
            await websocket.close(code=1008, reason="Session invalid")
            return
        now = datetime.now(timezone.utc)
        expires_at = db_sess.expires_at if db_sess.expires_at.tzinfo else db_sess.expires_at.replace(tzinfo=timezone.utc)
        if expires_at <= now:
            await websocket.accept()
            await websocket.send_text(json.dumps({"type": "error", "message": "Session revoked or expired"}))
            await websocket.close(code=1008, reason="Session expired")
            return

        user_repo = UserRepository(db_session)
        user = await user_repo.get_by_id(user_id)
        if not user or not user.is_active:
            await websocket.accept()
            await websocket.send_text(json.dumps({"type": "error", "message": "User inactive or not found"}))
            await websocket.close(code=1008, reason="User inactive")
            return

    await manager.connect(user_id, websocket, sid=sid)

    # Broadcast online presence to authorized contacts if user has an active session
    if sid:
        try:
            async with db_session_module.AsyncSessionLocal() as db_session:
                conn_repo = ConnectionRepository(db_session)
                contacts = await conn_repo.get_contacts(user_id)
                for c in contacts:
                    if manager.is_online(c.contact_id):
                        await manager.send_json(
                            c.contact_id,
                            {
                                "type": "presence",
                                "user_id": user_id,
                                "status": "online",
                            },
                        )
        except Exception:
            pass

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
            if not msg_type:
                continue

            # ==========================
            # 1. WebRTC Signaling Events
            # ==========================
            if msg_type == "offer":
                target_user_id = data.get("userId")
                offer = data.get("offer")
                caller_name = data.get("name") or user_name

                if not target_user_id or target_user_id == user_id:
                    await websocket.send_text(
                        json.dumps(
                            {
                                "type": "call-rejected",
                                "message": "Invalid call recipient",
                                "userId": user_id,
                            }
                        )
                    )
                    continue

                if not manager.is_online(target_user_id):
                    await websocket.send_text(
                        json.dumps(
                            {
                                "type": "call-rejected",
                                "message": "User is offline",
                                "userId": user_id,
                            }
                        )
                    )
                    continue

                # Verify accepted contact relationship before forwarding offer to online user
                async with db_session_module.AsyncSessionLocal() as session:
                    conn_repo = ConnectionRepository(session)
                    is_contact = await conn_repo.is_contact(user_id, target_user_id)

                if not is_contact:
                    await websocket.send_text(
                        json.dumps(
                            {
                                "type": "call-rejected",
                                "message": "Cannot call non-contact",
                                "userId": user_id,
                            }
                        )
                    )
                    continue

                manager.register_call(user_id, target_user_id)
                await manager.send_json(
                    target_user_id,
                    {
                        "type": "offer",
                        "offer": offer,
                        "userId": user_id,  # Caller ID derived securely from verified token
                        "name": caller_name,
                    },
                )

            elif msg_type == "answer":
                target_user_id = data.get("userId")
                answer = data.get("answer")
                if not target_user_id or not manager.is_online(target_user_id):
                    continue

                # Verify active call session or contact status
                if not manager.is_call_active(user_id, target_user_id):
                    async with db_session_module.AsyncSessionLocal() as session:
                        conn_repo = ConnectionRepository(session)
                        if not await conn_repo.is_contact(user_id, target_user_id):
                            continue
                    manager.register_call(user_id, target_user_id)

                await manager.send_json(
                    target_user_id,
                    {
                        "type": "answer",
                        "answer": answer,
                        "userId": user_id,
                    },
                )

            elif msg_type == "ICEcandidate":
                target_user_id = data.get("userId")
                candidate = data.get("candidate")
                if not target_user_id or not manager.is_online(target_user_id):
                    continue

                if not manager.is_call_active(user_id, target_user_id):
                    async with db_session_module.AsyncSessionLocal() as session:
                        conn_repo = ConnectionRepository(session)
                        if not await conn_repo.is_contact(user_id, target_user_id):
                            continue

                await manager.send_json(
                    target_user_id,
                    {
                        "type": "ICEcandidate",
                        "candidate": candidate,
                        "userId": user_id,
                    },
                )

            elif msg_type == "call-rejected":
                target_user_id = data.get("userId")
                if target_user_id:
                    manager.end_call(user_id, target_user_id)
                    if manager.is_online(target_user_id):
                        await manager.send_json(
                            target_user_id,
                            {
                                "type": "call-rejected",
                                "userId": user_id,
                                "message": data.get("message", "Call rejected"),
                            },
                        )

            elif msg_type == "call-ended":
                target_user_id = data.get("userId")
                if target_user_id:
                    manager.end_call(user_id, target_user_id)
                    if manager.is_online(target_user_id):
                        await manager.send_json(
                            target_user_id,
                            {
                                "type": "call-ended",
                                "userId": user_id,
                            },
                        )

            # ==========================
            # 2. Real-Time Chat Events
            # ==========================
            elif msg_type == "chat.message":
                conversation_id = data.get("conversation_id")
                content = data.get("content")
                if conversation_id and content:
                    try:
                        async with db_session_module.AsyncSessionLocal() as session:
                            service = ChatService(session)
                            msg_read = await service.send_message(
                                current_user_id=user_id,
                                conversation_id=conversation_id,
                                content=content,
                            )
                            # Acknowledge to sender that the message was saved
                            await websocket.send_text(
                                json.dumps(
                                    {
                                        "type": "chat.message_sent",
                                        "conversation_id": conversation_id,
                                        "message": msg_read.model_dump(mode="json"),
                                    }
                                )
                            )
                    except Exception as err:
                        logger.exception("WebSocket chat message could not be persisted")
                        safe_message = getattr(err, "message", None) or "Unable to send this message. Please retry."
                        await websocket.send_text(
                            json.dumps(
                                {
                                    "type": "chat.error",
                                    "conversation_id": conversation_id,
                                    "content": content,
                                    "message": safe_message,
                                }
                            )
                        )

            elif msg_type in ("chat.read", "chat.message_read"):
                conversation_id = data.get("conversation_id")
                if conversation_id:
                    try:
                        async with db_session_module.AsyncSessionLocal() as session:
                            service = ChatService(session)
                            await service.mark_as_read(
                                current_user_id=user_id,
                                conversation_id=conversation_id,
                            )
                    except Exception:
                        pass

            elif msg_type == "chat.message_deleted":
                message_id = data.get("message_id")
                if message_id:
                    try:
                        async with db_session_module.AsyncSessionLocal() as session:
                            service = ChatService(session)
                            await service.delete_message(
                                current_user_id=user_id,
                                message_id=message_id,
                            )
                    except Exception:
                        pass

            elif msg_type in ("chat.typing", "chat.stop_typing"):
                conversation_id = data.get("conversation_id")
                if conversation_id:
                    try:
                        async with db_session_module.AsyncSessionLocal() as session:
                            chat_repo = ChatRepository(session)
                            # Verify sender is authorized participant
                            part = await chat_repo.get_participant(conversation_id, user_id)
                            if not part:
                                continue
                            other_part = await chat_repo.get_other_participant(conversation_id, user_id)
                            if not other_part:
                                continue

                            recipient_id = other_part.user_id
                            if manager.is_online(recipient_id):
                                await manager.send_json(
                                    recipient_id,
                                    {
                                        "type": msg_type,
                                        "conversation_id": conversation_id,
                                        "user_id": user_id,
                                    },
                                )
                    except Exception:
                        pass

            elif msg_type == "presence.query":
                # User querying which of their contacts are online
                try:
                    async with db_session_module.AsyncSessionLocal() as session:
                        conn_repo = ConnectionRepository(session)
                        contacts = await conn_repo.get_contacts(user_id)
                        online_ids = [c.contact_id for c in contacts if manager.is_online(c.contact_id)]
                        await websocket.send_text(
                            json.dumps(
                                {
                                    "type": "presence.status",
                                    "online_user_ids": online_ids,
                                }
                            )
                        )
                except Exception:
                    pass

    except (WebSocketDisconnect, Exception):
        pass
    finally:
        manager.disconnect(user_id, websocket)

        # End any active call for this user
        peer_id = manager.get_call_peer(user_id)
        if peer_id and manager.is_online(peer_id):
            await manager.send_json(peer_id, {"type": "call-ended", "userId": user_id})

        # Notify contacts of offline presence if user has an active session
        if sid:
            try:
                async with db_session_module.AsyncSessionLocal() as session:
                    conn_repo = ConnectionRepository(session)
                    contacts = await conn_repo.get_contacts(user_id)
                    for c in contacts:
                        if manager.is_online(c.contact_id):
                            await manager.send_json(
                                c.contact_id,
                                {
                                    "type": "presence",
                                    "user_id": user_id,
                                    "status": "offline",
                                },
                            )
            except Exception:
                pass
