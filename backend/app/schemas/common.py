"""Shared domain constants, enumerations, and pagination schemas."""

from typing import Generic, List, TypeVar
from pydantic import BaseModel, Field

T = TypeVar("T")

GK_SUBCATEGORIES: List[str] = [
    "Indian General Knowledge",
    "World General Knowledge",
    "History",
    "Geography",
    "Science",
    "Technology",
    "Computer Science",
    "Current Affairs",
    "Sports",
    "Politics and Economy",
    "Art and Culture",
]

IQ_SUBCATEGORIES: List[str] = [
    "Numerical Reasoning",
    "Logical Reasoning",
    "Verbal Reasoning",
    "Pattern Recognition",
    "Spatial Reasoning",
    "Mathematical Aptitude",
    "Analytical Reasoning",
    "Critical Thinking",
    "Sequence Completion",
    "Problem Solving",
]

PERSONALITY_ASSESSMENT_TYPES: List[dict] = [
    {
        "slug": "big_five",
        "title": "Big Five Personality Assessment",
        "description": "Evaluates Openness, Conscientiousness, Extraversion, Agreeableness, and Emotional Stability (Neuroticism).",
        "dimensions": ["Openness", "Conscientiousness", "Extraversion", "Agreeableness", "Neuroticism"],
    },
    {
        "slug": "work_style",
        "title": "Work Style Assessment",
        "description": "Explores preferences around autonomy, structure, pacing, focus, and operational adaptability.",
        "dimensions": ["Autonomy", "Structure", "Pace", "Deep Focus", "Adaptability"],
    },
    {
        "slug": "leadership_style",
        "title": "Leadership Style Assessment",
        "description": "Examines tendencies toward visionary framing, coaching, consensus building, analytical rigor, and decisiveness.",
        "dimensions": ["Visionary", "Coaching", "Democratic", "Analytical", "Decisive"],
    },
    {
        "slug": "communication_style",
        "title": "Communication Style Assessment",
        "description": "Measures self-reported habits in assertiveness, active listening, clarity, diplomacy, and expressiveness.",
        "dimensions": ["Assertiveness", "Active Listening", "Clarity", "Diplomacy", "Expressiveness"],
    },
    {
        "slug": "decision_making",
        "title": "Decision-Making Style Assessment",
        "description": "Identifies balance between structured analysis, pattern intuition, collaboration, speed, and risk tolerance.",
        "dimensions": ["Analytical", "Intuitive", "Collaborative", "Decisive", "Risk Tolerance"],
    },
    {
        "slug": "emotional_intelligence",
        "title": "Emotional Intelligence Self-Assessment",
        "description": "Reflects self-perceived emotional awareness, regulation, empathy, intrinsic motivation, and social agility.",
        "dimensions": ["Self-Awareness", "Self-Regulation", "Empathy", "Motivation", "Social Skills"],
    },
    {
        "slug": "career_interest",
        "title": "Career Interest Assessment",
        "description": "Explores affinity across Investigative, Artistic, Social, Enterprising, Conventional, and Realistic work domains.",
        "dimensions": ["Investigative", "Artistic", "Social", "Enterprising", "Conventional", "Realistic"],
    },
    {
        "slug": "teamwork",
        "title": "Teamwork and Collaboration Assessment",
        "description": "Evaluates reliability, constructive feedback, conflict navigation, shared ownership, and inclusive habits.",
        "dimensions": ["Reliability", "Constructive Feedback", "Conflict Resolution", "Shared Ownership", "Inclusivity"],
    },
]

DEFAULT_DIFFICULTY_LEVELS: List[str] = ["easy", "medium", "hard"]

QUESTION_TYPES: List[str] = [
    "single_choice",
    "multiple_select",
    "true_false",
    "numerical",
    "sequence",
    "image_based",
    "logical_puzzle",
]


class MessageResponse(BaseModel):
    message: str


class PaginatedResponse(BaseModel, Generic[T]):
    items: List[T]
    total: int
    page: int = Field(ge=1)
    page_size: int = Field(ge=1, le=200)
    total_pages: int = Field(ge=0)
