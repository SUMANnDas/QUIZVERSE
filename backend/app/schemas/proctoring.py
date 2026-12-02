"""Proctoring consent, device checks, live telemetry, events, and admin review schemas."""

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field


class CameraCheckRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    frame_base64: str = Field(min_length=100, max_length=3_000_000)


class CameraCheckResponse(BaseModel):
    camera_ok: bool
    faces_detected: int
    lighting_ok: bool
    obstruction_detected: bool
    head_pose: str
    message: str
    camera_check_token: Optional[str] = None


class ProctoringConsentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    exam_session_id: str
    camera_permission_granted: bool
    monitoring_consent_accepted: bool
    snapshot_consent_accepted: bool = False


class BrowserEventRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    exam_session_id: str
    event_type: Literal[
        "tab_switch",
        "window_blur",
        "browser_minimized",
        "fullscreen_exit",
        "copy_attempt",
        "paste_attempt",
        "right_click",
        "print_attempt",
        "restricted_shortcut",
        "suspicious_navigation",
        "network_interruption",
        "camera_permission_revoked",
        "background_audio_detected",
        "mic_permission_revoked",
        "camera_covered",
    ]
    details: Dict[str, Any] = Field(default_factory=dict)


class FrameAnalyzeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    exam_session_id: str
    frame_base64: str = Field(min_length=100, max_length=3_000_000)
    consent_granted: bool = True


class ProctoringEventResponse(BaseModel):
    id: str
    exam_session_id: str
    proctoring_session_id: str
    event_type: str
    source: Literal["browser", "computer_vision", "system"]
    severity: Literal["low", "medium", "high"]
    risk_points: int
    details: Dict[str, Any]
    timestamp: datetime


class ProctoringSessionResponse(BaseModel):
    id: str
    exam_session_id: str
    user_id: str
    user_email: Optional[str] = None
    user_name: Optional[str] = None
    assessment_title: Optional[str] = None
    status: str
    camera_connected: bool
    face_status: str
    faces_detected: int
    head_pose: str
    gaze_status: str
    device_alerts: int
    browser_violations: int
    risk_score: int
    risk_level: Literal["normal", "low", "moderate", "high"]
    review_status: Literal["pending", "approved", "flagged", "invalidated"]
    admin_notes: Optional[str] = None
    latest_events: List[ProctoringEventResponse] = Field(default_factory=list)
    updated_at: datetime


class ProctoringReviewDecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["approve", "flag", "invalidate"]
    admin_notes: str = Field(min_length=3, max_length=1000)
