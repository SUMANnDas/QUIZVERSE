"""Schemas for shareable exam papers, custom question sets, and candidate invitation links."""

from datetime import datetime
from typing import List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field

from app.schemas.assessment import ProctoringPolicyConfig


class ShareCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=3, max_length=150)
    description: Optional[str] = Field(default=None, max_length=1000)
    target_kind: Literal["assessment_template", "custom_exam", "question_set", "personality"] = "custom_exam"
    assessment_id: Optional[str] = None
    personality_type: Optional[str] = None
    scale_points: Literal[5, 7] = 7
    question_ids: List[str] = Field(default_factory=list, max_length=60)
    category: Literal["general_knowledge", "iq_reasoning", "personality"] = "general_knowledge"
    subcategory: Optional[str] = Field(default=None, max_length=100)
    subcategories: List[str] = Field(default_factory=list, max_length=25)
    difficulty: str = Field(default="mixed", max_length=32)
    question_count: int = Field(default=10, ge=1, le=60)
    duration_minutes: int = Field(default=15, ge=2, le=180)
    exam_mode: Literal["standard", "adaptive", "practice"] = "standard"
    proctoring_policy: Optional[ProctoringPolicyConfig] = None
    expires_in_days: Optional[int] = Field(default=30, ge=1, le=365)
    max_attempts: Optional[int] = Field(default=None, ge=1, le=5000)


class ShareQuestionSummary(BaseModel):
    id: str
    statement: str
    category: str
    subcategory: str
    difficulty: str
    question_type: str


class SharePublicPreviewResponse(BaseModel):
    share_code: str
    title: str
    description: str
    target_kind: str
    creator_name: str
    assessment_id: Optional[str] = None
    personality_type: Optional[str] = None
    scale_points: int = 7
    category: str
    subcategory: Optional[str] = None
    subcategories: List[str] = Field(default_factory=list)
    difficulty: str
    question_count: int
    duration_minutes: int
    exam_mode: str
    proctoring_policy: ProctoringPolicyConfig
    attempts_count: int = 0
    max_attempts: Optional[int] = None
    expires_at: Optional[datetime] = None
    is_active: bool = True
    created_at: datetime
    preview_topics: List[str] = Field(default_factory=list)


class ShareRecordResponse(SharePublicPreviewResponse):
    id: str
    created_by: str
    share_path: str
    share_url: str
