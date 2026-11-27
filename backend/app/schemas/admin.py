"""Admin control panel, user management, audit logs, and system settings schemas."""

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field


class AdminUserStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["active", "suspended"]
    reason: Optional[str] = Field(default=None, max_length=300)


class AdminUserRoleUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: Literal["user", "admin"]


class RiskWeightsConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tab_switch: int = Field(default=10, ge=0, le=100)
    window_blur: int = Field(default=5, ge=0, le=100)
    fullscreen_exit: int = Field(default=10, ge=0, le=100)
    copy_attempt: int = Field(default=8, ge=0, le=100)
    paste_attempt: int = Field(default=12, ge=0, le=100)
    right_click: int = Field(default=4, ge=0, le=100)
    print_attempt: int = Field(default=15, ge=0, le=100)
    restricted_shortcut: int = Field(default=10, ge=0, le=100)
    face_absent_prolonged: int = Field(default=15, ge=0, le=100)
    multiple_faces: int = Field(default=30, ge=0, le=100)
    device_detected: int = Field(default=35, ge=0, le=100)
    camera_interruption: int = Field(default=15, ge=0, le=100)
    gaze_away_prolonged: int = Field(default=8, ge=0, le=100)
    head_pose_away_prolonged: int = Field(default=6, ge=0, le=100)


class SystemSettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    single_active_session: Optional[bool] = None
    adaptive_testing_enabled: Optional[bool] = None
    default_proctoring_enabled: Optional[bool] = None
    custom_difficulty_levels: Optional[List[str]] = None
    risk_weights: Optional[RiskWeightsConfig] = None
    event_dedup_window_seconds: Optional[int] = Field(default=None, ge=1, le=120)
    risk_decay_per_minute: Optional[int] = Field(default=None, ge=0, le=20)
    auto_pause_threshold: Optional[int] = Field(default=None, ge=30, le=100)
    auto_submit_threshold: Optional[int] = Field(default=None, ge=50, le=100)


class AuditLogResponse(BaseModel):
    id: str
    actor_id: str
    actor_email: str
    action: str
    target_type: str
    target_id: str
    details: Dict[str, Any]
    ip_address: Optional[str] = None
    created_at: datetime
