"""Pydantic schemas and configuration models for CV proctoring."""

from typing import List, Literal, Optional
from pydantic import BaseModel, Field


class CVConfig(BaseModel):
    min_face_confidence: float = Field(default=0.5, ge=0.1, le=0.99)
    dark_brightness_threshold: float = Field(default=18.0, ge=0.0, le=100.0)
    obstruction_std_threshold: float = Field(default=8.0, ge=0.0, le=50.0)
    frozen_diff_threshold: float = Field(default=0.8, ge=0.0, le=10.0)
    prolonged_absence_frames: int = Field(default=3, ge=1, le=30)
    prolonged_away_frames: int = Field(default=4, ge=1, le=30)
    yaw_threshold_deg: float = Field(default=24.0, ge=5.0, le=60.0)
    pitch_threshold_deg: float = Field(default=20.0, ge=5.0, le=60.0)
    yolo_enabled: bool = False
    yolo_model_path: str = "yolov8n.pt"
    yolo_confidence_threshold: float = Field(default=0.55, ge=0.2, le=0.95)


class DetectedDevice(BaseModel):
    label: str
    confidence: float
    bbox: List[int] = Field(default_factory=list)


class CVEvent(BaseModel):
    event_type: Literal[
        "no_face",
        "face_absent_prolonged",
        "face_disappeared",
        "face_reappeared",
        "multiple_faces",
        "head_pose_away_prolonged",
        "gaze_away_prolonged",
        "device_detected",
        "camera_interruption",
    ]
    severity: Literal["low", "medium", "high"]
    details: dict = Field(default_factory=dict)


class FrameAnalysisResult(BaseModel):
    camera_ok: bool
    camera_verified_person: bool = False
    obstruction_detected: bool = False
    frozen_frame_detected: bool = False
    lighting_ok: bool = True
    faces_detected: int = 0
    face_status: Literal["no_face", "one_face", "multiple_faces", "camera_error"] = "no_face"
    head_pose: Literal["facing_screen", "looking_left", "looking_right", "looking_up", "looking_down", "unknown"] = "unknown"
    yaw_deg: Optional[float] = None
    pitch_deg: Optional[float] = None
    gaze_status: Literal["center", "away", "unknown"] = "unknown"
    devices_detected: List[DetectedDevice] = Field(default_factory=list)
    events: List[CVEvent] = Field(default_factory=list)
    processing_ms: float = 0.0
    privacy_note: str = "Processed ephemerally in memory; raw frame discarded."
