"""Authenticated WebSocket endpoints for real-time Admin proctoring monitoring and exam session telemetry."""

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status

from app.security.jwt_tokens import TokenValidationError, decode_access_token
from app.services.proctoring_service import ws_manager

router = APIRouter(prefix="/ws", tags=["WebSockets"])


@router.websocket("/admin/proctoring")
async def admin_proctoring_ws(websocket: WebSocket, token: str = "") -> None:
    try:
        claims = decode_access_token(token)
        if claims.get("role") != "admin":
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            return
    except TokenValidationError:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    await ws_manager.connect_admin(websocket)
    try:
        await websocket.send_json({"type": "connected", "channel": "admin_proctoring"})
        while True:
            # Keep socket alive and echo ping/heartbeat
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        await ws_manager.disconnect_admin(websocket)


@router.websocket("/proctoring/{exam_session_id}")
async def session_proctoring_ws(websocket: WebSocket, exam_session_id: str, token: str = "") -> None:
    try:
        decode_access_token(token)
    except TokenValidationError:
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
        await ws_manager.disconnect_session(exam_session_id, websocket)
