"""Standalone FastAPI + WebSocket microservice for Computer Vision Proctoring."""

import hmac
import os
from typing import Optional
from fastapi import FastAPI, Header, HTTPException, WebSocket, WebSocketDisconnect, status
from pydantic import BaseModel, Field

from computer_vision.models.schemas import CVConfig, FrameAnalysisResult
from computer_vision.proctoring.pipeline import ProctoringFramePipeline

cv_config = CVConfig(
    yolo_enabled=os.getenv("YOLO_ENABLED", "false").lower() == "true",
    yolo_model_path=os.getenv("YOLO_MODEL_PATH", "yolov8n.pt"),
    yolo_confidence_threshold=float(os.getenv("YOLO_CONFIDENCE_THRESHOLD", "0.55")),
)

pipeline = ProctoringFramePipeline(config=cv_config)
app = FastAPI(title="QUIZVERSE Computer Vision Service", version="1.0.0")


class FramePayload(BaseModel):
    session_id: str = Field(min_length=1, max_length=128)
    frame_base64: str = Field(min_length=50, max_length=4_000_000)
    consent_granted: bool = True
    track_temporal: bool = True


def _verify_internal_key(x_cv_key: Optional[str]) -> None:
    expected = os.getenv("CV_SERVICE_API_KEY", "").strip()
    is_prod = os.getenv("APP_ENV", "").strip().lower() == "production"
    if is_prod and not expected:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="CV service key misconfigured")
    if expected:
        if not x_cv_key or not hmac.compare_digest(x_cv_key, expected):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid CV service key")


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "yolo_enabled": cv_config.yolo_enabled,
        "yolo_ready": pipeline.device_detector.is_ready,
    }


@app.post("/analyze-frame", response_model=FrameAnalysisResult)
async def analyze_frame(payload: FramePayload, x_cv_key: Optional[str] = Header(default=None)) -> FrameAnalysisResult:
    _verify_internal_key(x_cv_key)
    if not payload.consent_granted:
        raise HTTPException(status_code=403, detail="Explicit user consent is required prior to frame processing")
    return pipeline.analyze_base64_frame(
        session_id=payload.session_id,
        frame_base64=payload.frame_base64,
        track_temporal=payload.track_temporal,
    )


@app.delete("/session/{session_id}")
def clear_session(session_id: str, x_cv_key: Optional[str] = Header(default=None)) -> dict:
    _verify_internal_key(x_cv_key)
    pipeline.tracker.clear_session(session_id)
    return {"cleared": True}


@app.websocket("/ws/analyze/{session_id}")
async def ws_analyze(websocket: WebSocket, session_id: str) -> None:
    expected = os.getenv("CV_SERVICE_API_KEY", "").strip()
    is_prod = os.getenv("APP_ENV", "").strip().lower() == "production"
    supplied = websocket.headers.get("x-cv-key") or websocket.query_params.get("key") or ""
    if (is_prod and not expected) or (expected and not hmac.compare_digest(supplied, expected)):
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return
    await websocket.accept()
    try:
        while True:
            data = await websocket.receive_json()
            if not data.get("consent_granted", False):
                await websocket.send_json({"error": "Explicit consent required"})
                continue
            frame_b64 = data.get("frame_base64", "")
            result = pipeline.analyze_base64_frame(
                session_id=session_id,
                frame_base64=frame_b64,
                track_temporal=True,
            )
            await websocket.send_json(result.model_dump())
    except WebSocketDisconnect:
        pipeline.tracker.clear_session(session_id)
    finally:
        pipeline.tracker.clear_session(session_id)
