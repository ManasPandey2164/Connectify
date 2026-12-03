import json
from typing import Any, Dict, Optional
from fastapi import WebSocket


import asyncio
import json
from typing import Any, Dict, Optional
from fastapi import WebSocket


class ConnectionManager:
    def __init__(self):
        # Map user_id -> WebSocket connection
        self.active_connections: Dict[str, WebSocket] = {}
        # Map user_id -> session_token (sid)
        self.active_sessions: Dict[str, str] = {}
        # Map user_id -> active call peer user_id
        self.active_calls: Dict[str, str] = {}

    async def connect(
        self, user_id: str, websocket: WebSocket, sid: Optional[str] = None
    ) -> None:
        await websocket.accept()
        # If user is already connected from another tab/device, close the previous one
        if user_id in self.active_connections:
            old_socket = self.active_connections[user_id]
            try:
                await old_socket.close(code=1000, reason="Replaced by new connection")
            except Exception:
                pass
        self.active_connections[user_id] = websocket
        if sid:
            self.active_sessions[user_id] = sid

    def disconnect(self, user_id: str, websocket: Optional[WebSocket] = None) -> None:
        if user_id in self.active_connections:
            if websocket is None or self.active_connections[user_id] == websocket:
                del self.active_connections[user_id]
                self.active_sessions.pop(user_id, None)

        # Clean up any active call session for this user
        peer_id = self.active_calls.pop(user_id, None)
        if peer_id:
            self.active_calls.pop(peer_id, None)

    def is_online(self, user_id: str) -> bool:
        return user_id in self.active_connections

    def get_session_id(self, user_id: str) -> Optional[str]:
        return self.active_sessions.get(user_id)

    def register_call(self, caller_id: str, recipient_id: str) -> None:
        self.active_calls[caller_id] = recipient_id
        self.active_calls[recipient_id] = caller_id

    def is_call_active(self, user_a: str, user_b: str) -> bool:
        return self.active_calls.get(user_a) == user_b

    def end_call(self, user_a: str, user_b: str) -> None:
        if self.active_calls.get(user_a) == user_b:
            self.active_calls.pop(user_a, None)
        if self.active_calls.get(user_b) == user_a:
            self.active_calls.pop(user_b, None)

    def get_call_peer(self, user_id: str) -> Optional[str]:
        return self.active_calls.get(user_id)

    async def close_user_connection(
        self, user_id: str, code: int = 1008, reason: str = "Connection closed"
    ) -> None:
        ws = self.active_connections.get(user_id)
        if ws:
            try:
                await ws.close(code=code, reason=reason)
            except Exception:
                pass
            self.disconnect(user_id, ws)

    def close_user_session(self, user_id: str, sid: Optional[str] = None) -> None:
        current_sid = self.active_sessions.get(user_id)
        if sid is None or current_sid == sid:
            ws = self.active_connections.get(user_id)
            if ws:
                try:
                    loop = asyncio.get_running_loop()
                    loop.create_task(
                        self.close_user_connection(
                            user_id, code=1008, reason="Session revoked or logged out"
                        )
                    )
                except RuntimeError:
                    self.disconnect(user_id, ws)

    async def send_json(self, user_id: str, data: Dict[str, Any]) -> bool:
        websocket = self.active_connections.get(user_id)
        if websocket:
            try:
                await websocket.send_text(json.dumps(data))
                return True
            except Exception:
                self.disconnect(user_id, websocket)
                return False
        return False


# Global singleton connection manager
manager = ConnectionManager()
