"""Assessment discovery, catalog metadata, and public platform statistics endpoints."""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import default_rate_limit, get_current_user
from app.core.database import get_database
from app.repositories.base import oid, serialize_doc
from app.schemas.assessment import AssessmentPublicResponse
from app.schemas.common import GK_SUBCATEGORIES, IQ_SUBCATEGORIES, PERSONALITY_ASSESSMENT_TYPES
from app.services.personality_service import PERSONALITY_BANKS
from app.services.question_service import get_catalog_metadata

router = APIRouter(prefix="/assessments", tags=["Assessments"])


@router.get("/catalog")
async def get_catalog() -> dict:
    meta = await get_catalog_metadata()
    return {
        **meta,
        "personality_assessments": [
            {**item, "item_count": len(PERSONALITY_BANKS.get(item["slug"], []))}
            for item in PERSONALITY_ASSESSMENT_TYPES
        ],
    }


@router.get("/public/stats")
async def get_public_platform_stats() -> dict:
    db = get_database()
    total_questions = await db["questions"].count_documents({"validation_status": "verified", "is_active": True})
    completed_exams = await db["examination_results"].count_documents({})
    completed_personality = await db["personality_profiles"].count_documents({})
    total_users = await db["users"].count_documents({})
    return {
        "verified_questions": total_questions,
        "subcategories_count": len(GK_SUBCATEGORIES) + len(IQ_SUBCATEGORIES),
        "personality_frameworks": len(PERSONALITY_ASSESSMENT_TYPES),
        "assessments_completed": completed_exams + completed_personality,
        "registered_learners": total_users,
    }


@router.get("/", response_model=List[AssessmentPublicResponse], dependencies=[Depends(default_rate_limit)])
async def list_available_assessments(
    category: Optional[str] = None,
    _: dict = Depends(get_current_user),
) -> list:
    db = get_database()
    query: dict = {"is_active": True}
    if category:
        query["category"] = category
    docs = await db["assessments"].find(query).sort("created_at", -1).limit(50).to_list(length=50)
    return [serialize_doc(d) for d in docs]


@router.get("/{assessment_id}", response_model=AssessmentPublicResponse)
async def get_assessment_detail(assessment_id: str, _: dict = Depends(get_current_user)) -> dict:
    db = get_database()
    doc = await db["assessments"].find_one({"_id": oid(assessment_id, "assessment_id"), "is_active": True})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assessment not found")
    return serialize_doc(doc)
