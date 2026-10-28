import json
from typing import Any, Dict, Optional
from fastapi import WebSocket


class ConnectionManager:
    def __init__(self):
        # Map user_id -> WebSocket connection
        self.active_connections: Dict[str, WebSocket] = {}

    async def connect(self, user_id: str, websocket: WebSocket) -> None:
        await websocket.accept()
        # If user is already connected from another tab/device, close the previous one
        if user_id in self.active_connections:
            old_socket = self.active_connections[user_id]
            try:
                await old_socket.close(code=1000, reason="Replaced by new connection")
            except Exception:
                pass
        self.active_connections[user_id] = websocket

    def disconnect(self, user_id: str, websocket: Optional[WebSocket] = None) -> None:
        if user_id in self.active_connections:
            # Only remove if the socket matches the current active socket
            if websocket is None or self.active_connections[user_id] == websocket:
                del self.active_connections[user_id]

    def is_online(self, user_id: str) -> bool:
        return user_id in self.active_connections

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
