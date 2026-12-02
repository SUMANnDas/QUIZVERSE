"""Pydantic schemas for Personality Assessment Engine and Profile Reports."""

from datetime import datetime
from typing import Dict, List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field


class PersonalityItemPublic(BaseModel):
    item_id: str
    statement: str
    trait: str
    assessment_type: str


class StartPersonalityRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    assessment_type: Literal[
        "big_five",
        "work_style",
        "leadership_style",
        "communication_style",
        "decision_making",
        "emotional_intelligence",
        "career_interest",
        "teamwork",
        "learning_style",
        "stress_resilience",
        "creativity_innovation",
        "conflict_negotiation",
    ]
    scale_points: Literal[5, 7] = 5
    share_code: Optional[str] = Field(default=None, max_length=64)


class PersonalitySessionResponse(BaseModel):
    session_id: str
    assessment_type: str
    title: str
    description: str
    disclaimer: str
    status: str
    scale_points: Literal[5, 7] = 5
    items: List[PersonalityItemPublic]
    responses: Dict[str, int]
    context_tags: Dict[str, str] = Field(default_factory=dict)
    flagged_items: List[str] = Field(default_factory=list)
    started_at: datetime


class SavePersonalityResponseRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    item_id: str
    likert_value: int = Field(ge=1, le=7)
    context_tag: Optional[Literal["consistent", "situational", "aspirational"]] = None
    flagged: Optional[bool] = None


class TraitScoreDetail(BaseModel):
    trait: str
    score: float = Field(ge=0.0, le=100.0)
    band: Literal["Low", "Moderate", "High"]
    interpretation: str


class PersonalityProfileResponse(BaseModel):
    profile_id: str
    session_id: str
    assessment_type: str
    title: str
    overall_summary: str
    trait_scores: List[TraitScoreDetail]
    strength_indicators: List[str]
    development_areas: List[str]
    work_environment_preferences: List[str]
    communication_tendencies: List[str]
    disclaimer: str
    created_at: datetime
