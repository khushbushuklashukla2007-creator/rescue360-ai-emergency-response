"""Authenticated WebSocket endpoints for real-time emergency tracking."""

import json

import jwt
from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect

from app.core.database import SessionLocal
from app.core.security import decode_token
from app.core.ws_manager import ws_manager
from app.models.common import UserRole
from app.models.emergencies import Emergency
from app.models.users import User
from app.services.emergency_service import can_view_emergency

router = APIRouter()


@router.websocket("/ws/tracking/{emergency_id}")
async def tracking_websocket(
    websocket: WebSocket,
    emergency_id: str,
    token: str = Query(...),
) -> None:
    """Authenticate JWT + authorize access before subscribing to live emergency updates."""
    try:
        payload = decode_token(token, expected_type="access")
        user_id = payload.get("sub")
    except jwt.PyJWTError:
        await websocket.close(code=4401, reason="Invalid or expired token")
        return

    with SessionLocal() as db:
        user = db.query(User).filter(User.id == user_id, User.is_active.is_(True)).first()
        emg = db.query(Emergency).filter(Emergency.id == emergency_id).first()
        if user is None or emg is None or not can_view_emergency(user, emg, db):
            await websocket.close(code=4403, reason="Forbidden")
            return
        initial_event = {
            "event": "connected",
            "emergency_id": emg.id,
            "reference_code": emg.reference_code,
            "status": emg.status.value,
        }

    await ws_manager.connect(emergency_id, websocket)
    await websocket.send_text(json.dumps(initial_event))
    try:
        while True:
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_text(json.dumps({"event": "pong"}))
    except WebSocketDisconnect:
        ws_manager.disconnect(emergency_id, websocket)


@router.websocket("/ws/admin/feed")
async def admin_feed_websocket(
    websocket: WebSocket,
    token: str = Query(...),
) -> None:
    """Live event feed for the Admin Command Dashboard."""
    try:
        payload = decode_token(token, expected_type="access")
        user_id = payload.get("sub")
    except jwt.PyJWTError:
        await websocket.close(code=4401, reason="Invalid or expired token")
        return

    with SessionLocal() as db:
        user = db.query(User).filter(User.id == user_id, User.is_active.is_(True)).first()
        if user is None or user.role != UserRole.ADMIN:
            await websocket.close(code=4403, reason="Admin access required")
            return

    await ws_manager.connect_admin(websocket)
    await websocket.send_text(json.dumps({"event": "admin_feed_connected"}))
    try:
        while True:
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_text(json.dumps({"event": "pong"}))
    except WebSocketDisconnect:
        ws_manager.disconnect_admin(websocket)
