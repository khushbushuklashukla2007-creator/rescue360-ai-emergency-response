"""In-memory WebSocket connection manager for real-time emergency tracking."""

import json
from collections import defaultdict
from typing import Any

from fastapi import WebSocket


class TrackingConnectionManager:
    """Tracks authenticated WebSocket clients subscribed to an emergency ID."""

    def __init__(self) -> None:
        self._channels: dict[str, set[WebSocket]] = defaultdict(set)
        self._admin_feed: set[WebSocket] = set()

    async def connect(self, emergency_id: str, websocket: WebSocket) -> None:
        await websocket.accept()
        self._channels[emergency_id].add(websocket)

    def disconnect(self, emergency_id: str, websocket: WebSocket) -> None:
        channel = self._channels.get(emergency_id)
        if channel:
            channel.discard(websocket)
            if not channel:
                self._channels.pop(emergency_id, None)

    async def connect_admin(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self._admin_feed.add(websocket)

    def disconnect_admin(self, websocket: WebSocket) -> None:
        self._admin_feed.discard(websocket)

    async def broadcast(self, emergency_id: str, payload: dict[str, Any]) -> None:
        message = json.dumps(payload, default=str)
        dead: list[WebSocket] = []
        for ws in list(self._channels.get(emergency_id, set())):
            try:
                await ws.send_text(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(emergency_id, ws)

        dead_admin: list[WebSocket] = []
        for ws in list(self._admin_feed):
            try:
                await ws.send_text(message)
            except Exception:
                dead_admin.append(ws)
        for ws in dead_admin:
            self.disconnect_admin(ws)


ws_manager = TrackingConnectionManager()
