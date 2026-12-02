"""Question bank, import, validation, and external acquisition schemas."""

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional, Union
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.security.sanitizer import is_safe_image_data_url


class QuestionOptionSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=1, max_length=32)
    text: str = Field(min_length=1, max_length=1000)


class QuestionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    statement: str = Field(min_length=5, max_length=3000)
    category: Literal["general_knowledge", "iq_reasoning"]
    subcategory: str = Field(min_length=2, max_length=100)
    difficulty: str = Field(min_length=2, max_length=32)
    question_type: Literal[
        "single_choice",
        "multiple_select",
        "true_false",
        "numerical",
        "sequence",
        "image_based",
        "logical_puzzle",
    ]
    options: List[QuestionOptionSchema] = Field(default_factory=list)
    correct_answer: Union[str, float, int, List[str]]
    numerical_tolerance: float = Field(default=0.01, ge=0.0, le=100.0)
    explanation: str = Field(min_length=3, max_length=3000)
    tags: List[str] = Field(default_factory=list, max_length=15)
    time_recommendation_sec: int = Field(default=60, ge=10, le=900)
    source: str = Field(default="admin_manual", max_length=200)
    image_data_url: Optional[str] = Field(default=None, max_length=200000)
    validation_status: Literal["verified", "pending_review", "rejected"] = "verified"

    @field_validator("difficulty")
    @classmethod
    def normalize_difficulty(cls, v: str) -> str:
        return v.strip().lower()

    @field_validator("image_data_url")
    @classmethod
    def validate_image_uri(cls, v: Optional[str]) -> Optional[str]:
        if v is None or v == "":
            return None
        if not is_safe_image_data_url(v):
            raise ValueError("image_data_url must be a valid base64 image data URI without scripts")
        return v


class QuestionUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    statement: Optional[str] = Field(default=None, min_length=5, max_length=3000)
    category: Optional[Literal["general_knowledge", "iq_reasoning"]] = None
    subcategory: Optional[str] = Field(default=None, min_length=2, max_length=100)
    difficulty: Optional[str] = Field(default=None, min_length=2, max_length=32)
    question_type: Optional[
        Literal[
            "single_choice",
            "multiple_select",
            "true_false",
            "numerical",
            "sequence",
            "image_based",
            "logical_puzzle",
        ]
    ] = None
    options: Optional[List[QuestionOptionSchema]] = None
    correct_answer: Optional[Union[str, float, int, List[str]]] = None
    numerical_tolerance: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    explanation: Optional[str] = Field(default=None, min_length=3, max_length=3000)
    tags: Optional[List[str]] = None
    time_recommendation_sec: Optional[int] = Field(default=None, ge=10, le=900)
    source: Optional[str] = Field(default=None, max_length=200)
    image_data_url: Optional[str] = Field(default=None, max_length=200000)
    validation_status: Optional[Literal["verified", "pending_review", "rejected"]] = None
    is_active: Optional[bool] = None

    @field_validator("image_data_url")
    @classmethod
    def validate_update_image_uri(cls, v: Optional[str]) -> Optional[str]:
        if v is None or v == "":
            return None
        if not is_safe_image_data_url(v):
            raise ValueError("image_data_url must be a valid base64 image data URI without scripts")
        return v


class QuestionPublicForExam(BaseModel):
    """Sanitized question payload delivered during active examinations (NEVER includes answer key)."""

    question_id: str
    statement: str
    category: str
    subcategory: str
    difficulty: str
    question_type: str
    options: List[QuestionOptionSchema] = Field(default_factory=list)
    time_recommendation_sec: int
    image_data_url: Optional[str] = None
    tags: List[str] = Field(default_factory=list)


class QuestionAdminResponse(BaseModel):
    id: str
    statement: str
    category: str
    subcategory: str
    difficulty: str
    question_type: str
    options: List[QuestionOptionSchema]
    correct_answer: Union[str, float, int, List[str]]
    numerical_tolerance: float
    explanation: str
    tags: List[str]
    time_recommendation_sec: int
    source: str
    image_data_url: Optional[str] = None
    validation_status: str
    is_seed: bool
    is_active: bool
    created_at: datetime


class QuestionValidationAction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    validation_status: Literal["verified", "pending_review", "rejected"]
    notes: Optional[str] = Field(default=None, max_length=500)


class QuestionImportResult(BaseModel):
    imported_count: int
    duplicate_count: int
    rejected_count: int
    errors: List[Dict[str, Any]] = Field(default_factory=list)


class ExternalSyncRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    provider: Literal["opentdb", "curated_dataset", "ai_extension"] = "opentdb"
    amount: int = Field(default=10, ge=1, le=50)
    category: Literal["general_knowledge", "iq_reasoning"] = "general_knowledge"
    subcategory: Optional[str] = None
    difficulty: Optional[Literal["easy", "medium", "hard"]] = None
