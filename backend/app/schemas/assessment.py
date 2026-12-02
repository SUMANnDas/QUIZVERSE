"""Assessment configuration, examination session, answer submission, and result analytics schemas."""

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional, Union
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.question import QuestionPublicForExam


class DifficultyDistribution(BaseModel):
    model_config = ConfigDict(extra="forbid")
    easy: int = Field(default=30, ge=0, le=100)
    medium: int = Field(default=40, ge=0, le=100)
    hard: int = Field(default=30, ge=0, le=100)

    @model_validator(mode="after")
    def sum_to_hundred(self) -> "DifficultyDistribution":
        if self.easy + self.medium + self.hard != 100:
            raise ValueError("Difficulty distribution percentages must sum to 100")
        return self


class ProctoringPolicyConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: bool = True
    webcam_required: bool = False
    require_camera_presence: bool = True
    audio_monitoring_required: bool = True
    max_audio_warnings: int = Field(default=2, ge=1, le=5)
    desktop_only: bool = False
    fullscreen_required: bool = True
    auto_submit_on_tab_switch: bool = True
    max_camera_warnings: int = Field(default=3, ge=1, le=10)
    max_tab_switches: int = Field(default=1, ge=1, le=50)
    max_fullscreen_exits: int = Field(default=4, ge=1, le=50)
    auto_submit_on_high_risk: bool = False
    high_risk_threshold: int = Field(default=85, ge=40, le=100)


class AssessmentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=3, max_length=150)
    slug: str = Field(min_length=3, max_length=100, pattern=r"^[a-z0-9-]+$")
    description: str = Field(min_length=10, max_length=2000)
    category: Literal["general_knowledge", "iq_reasoning", "personality"]
    subcategories: List[str] = Field(default_factory=list)
    personality_type: Optional[str] = None
    default_difficulty: str = "medium"
    question_count: int = Field(default=15, ge=5, le=100)
    duration_minutes: int = Field(default=20, ge=2, le=180)
    adaptive_enabled: bool = False
    difficulty_distribution: DifficultyDistribution = Field(default_factory=DifficultyDistribution)
    show_explanations_on_submit: bool = True
    allow_resume: bool = True
    proctoring_policy: ProctoringPolicyConfig = Field(default_factory=ProctoringPolicyConfig)
    available_from: Optional[datetime] = None
    available_until: Optional[datetime] = None
    is_active: bool = True


class AssessmentUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: Optional[str] = Field(default=None, min_length=3, max_length=150)
    description: Optional[str] = Field(default=None, min_length=10, max_length=2000)
    subcategories: Optional[List[str]] = None
    default_difficulty: Optional[str] = None
    question_count: Optional[int] = Field(default=None, ge=5, le=100)
    duration_minutes: Optional[int] = Field(default=None, ge=2, le=180)
    adaptive_enabled: Optional[bool] = None
    difficulty_distribution: Optional[DifficultyDistribution] = None
    show_explanations_on_submit: Optional[bool] = None
    allow_resume: Optional[bool] = None
    proctoring_policy: Optional[ProctoringPolicyConfig] = None
    available_from: Optional[datetime] = None
    available_until: Optional[datetime] = None
    is_active: Optional[bool] = None


class AssessmentPublicResponse(BaseModel):
    id: str
    title: str
    slug: str
    description: str
    category: str
    subcategories: List[str]
    personality_type: Optional[str] = None
    default_difficulty: str
    question_count: int
    duration_minutes: int
    adaptive_enabled: bool
    difficulty_distribution: DifficultyDistribution
    show_explanations_on_submit: bool
    allow_resume: bool
    proctoring_policy: ProctoringPolicyConfig
    available_from: Optional[datetime] = None
    available_until: Optional[datetime] = None
    is_active: bool


class StartExamRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    assessment_id: Optional[str] = None
    share_code: Optional[str] = Field(default=None, max_length=64)
    category: Literal["general_knowledge", "iq_reasoning"] = "general_knowledge"
    subcategory: Optional[str] = None
    difficulty: str = Field(default="mixed", max_length=32)
    question_count: int = Field(default=10, ge=1, le=60)
    duration_minutes: int = Field(default=15, ge=2, le=180)
    exam_mode: Literal["standard", "adaptive", "practice"] = "standard"
    proctoring_consent: bool = False
    webcam_enabled: bool = False
    mic_enabled: bool = False
    camera_check_token: Optional[str] = None
    client_device_type: Literal["desktop", "tablet", "mobile"] = "desktop"


class AnswerRecordState(BaseModel):
    question_id: str
    selected_answer: Optional[Union[str, float, int, List[str]]] = None
    marked_for_review: bool = False
    time_spent_sec: int = 0
    saved_at: Optional[datetime] = None


class ExamSessionStateResponse(BaseModel):
    session_id: str
    assessment_title: str
    category: str
    subcategory: Optional[str] = None
    exam_mode: str
    status: str
    started_at: datetime
    expires_at: datetime
    remaining_seconds: int
    total_questions: int
    current_difficulty: str
    proctoring_session_id: Optional[str] = None
    proctoring_policy: ProctoringPolicyConfig
    webcam_enabled: bool = False
    mic_enabled: bool = False
    camera_locked: bool = False
    camera_lock_reason: Optional[str] = None
    audio_warning_count: int = 0
    questions: List[QuestionPublicForExam]
    answers: Dict[str, AnswerRecordState]


class SaveAnswerRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question_id: str
    selected_answer: Optional[Union[str, float, int, List[str]]] = None
    marked_for_review: bool = False
    time_spent_sec: int = Field(default=0, ge=0, le=7200)


class SaveAnswerResponse(BaseModel):
    saved: bool
    saved_at: datetime
    remaining_seconds: int
    adaptive_next_question: Optional[QuestionPublicForExam] = None
    current_difficulty: str


class SubmitExamRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    auto_submitted: bool = False
    reason: Optional[str] = Field(default=None, max_length=200)


class QuestionBreakdownItem(BaseModel):
    question_id: str
    statement: str
    subcategory: str
    difficulty: str
    question_type: str
    user_answer: Optional[Union[str, float, int, List[str]]] = None
    correct_answer: Optional[Union[str, float, int, List[str]]] = None
    is_correct: bool
    is_unanswered: bool
    explanation: Optional[str] = None
    time_spent_sec: int = 0


class CategoryMetric(BaseModel):
    name: str
    total: int
    correct: int
    accuracy_pct: float


class ExamResultResponse(BaseModel):
    result_id: str
    session_id: str
    assessment_title: str
    category: str
    exam_mode: str
    total_questions: int
    correct_count: int
    incorrect_count: int
    unanswered_count: int
    raw_score: float
    max_score: float
    weighted_score_pct: float
    accuracy_pct: float
    time_taken_sec: int
    avg_time_per_question_sec: float
    category_breakdown: List[CategoryMetric]
    difficulty_breakdown: List[CategoryMetric]
    strengths: List[str]
    weaknesses: List[str]
    improvement_suggestions: List[str]
    review_status: Literal["approved", "flagged", "under_review", "invalidated"]
    submit_reason: Optional[str] = None
    proctoring_risk_score: int
    proctoring_risk_level: str
    show_explanations: bool
    question_breakdown: List[QuestionBreakdownItem]
    submitted_at: datetime
