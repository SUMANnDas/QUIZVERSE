"""Authenticated WebSocket endpoints for real-time Admin proctoring monitoring and exam session telemetry."""

from bson import ObjectId
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status

from app.core.database import get_database
from app.repositories.base import oid
from app.security.jwt_tokens import TokenValidationError, consume_ws_ticket, decode_access_token
from app.services.proctoring_service import ws_manager

router = APIRouter(prefix="/ws", tags=["WebSockets"])


async def _authenticate_ws_user(ticket: str, token: str, purpose: str, target_id: str = "") -> dict | None:
    try:
        if ticket:
            claims = consume_ws_ticket(ticket, expected_purpose=purpose, expected_target_id=target_id)
        elif token:
            claims = decode_access_token(token)
        else:
            return None
    except TokenValidationError:
        return None

    uid = claims.get("sub", "")
    if not ObjectId.is_valid(uid):
        return None
    db = get_database()
    user = await db["users"].find_one({"_id": ObjectId(uid)})
    if not user or user.get("status") == "suspended":
        return None
    return user


@router.websocket("/admin/proctoring")
async def admin_proctoring_ws(websocket: WebSocket, ticket: str = "", token: str = "") -> None:
    user = await _authenticate_ws_user(ticket, token, purpose="admin_proctoring")
    if not user or user.get("role") != "admin":
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    await ws_manager.connect_admin(websocket)
    try:
        await websocket.send_json({"type": "connected", "channel": "admin_proctoring"})
        while True:
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        pass
    finally:
        await ws_manager.disconnect_admin(websocket)


@router.websocket("/proctoring/{exam_session_id}")
async def session_proctoring_ws(websocket: WebSocket, exam_session_id: str, ticket: str = "", token: str = "") -> None:
    user = await _authenticate_ws_user(ticket, token, purpose="session_proctoring", target_id=exam_session_id)
    if not user:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    db = get_database()
    try:
        sess = await db["examination_sessions"].find_one({"_id": oid(exam_session_id, "exam_session_id")})
    except Exception:
        sess = None
    if not sess or (sess["user_id"] != str(user["_id"]) and user.get("role") != "admin"):
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    await ws_manager.connect_session(exam_session_id, websocket)
    try:
        await websocket.send_json({"type": "connected", "exam_session_id": exam_session_id})
        while True:
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        pass
    finally:
        await ws_manager.disconnect_session(exam_session_id, websocket)
