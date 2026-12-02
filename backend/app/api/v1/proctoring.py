"""Proctoring API routes: pre-exam camera verification, consent, browser events, and CV frame processing."""

from fastapi import APIRouter, Depends

from app.api.deps import get_current_user, proctor_rate_limit
from app.schemas.proctoring import (
    BrowserEventRequest,
    CameraCheckRequest,
    CameraCheckResponse,
    FrameAnalyzeRequest,
    ProctoringConsentRequest,
)
from app.services import proctoring_service

router = APIRouter(prefix="/proctoring", tags=["Proctoring"])


@router.post("/camera-check", response_model=CameraCheckResponse, dependencies=[Depends(proctor_rate_limit)])
async def camera_check(payload: CameraCheckRequest, user: dict = Depends(get_current_user)) -> CameraCheckResponse:
    return await proctoring_service.run_camera_check(payload.frame_base64, user_id=str(user["_id"]))


@router.post("/consent", dependencies=[Depends(proctor_rate_limit)])
async def record_consent(payload: ProctoringConsentRequest, user: dict = Depends(get_current_user)) -> dict:
    return await proctoring_service.record_consent(user, payload)


@router.post("/browser-event", dependencies=[Depends(proctor_rate_limit)])
async def report_browser_event(payload: BrowserEventRequest, user: dict = Depends(get_current_user)) -> dict:
    return await proctoring_service.process_browser_event(user, payload)


@router.post("/frame", dependencies=[Depends(proctor_rate_limit)])
async def analyze_live_frame(payload: FrameAnalyzeRequest, user: dict = Depends(get_current_user)) -> dict:
    return await proctoring_service.process_cv_frame(user, payload)
