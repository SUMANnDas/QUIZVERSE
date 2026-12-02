"""Personality assessment session, response saving, profile generation, and PDF export endpoints."""

from fastapi import APIRouter, Depends, Response

from app.api.deps import get_current_user
from app.core.database import get_database
from app.repositories.base import paginate_collection
from app.schemas.personality import (
    PersonalityProfileResponse,
    PersonalitySessionResponse,
    SavePersonalityResponseRequest,
    StartPersonalityRequest,
)
from app.services import personality_service
from app.services.pdf_service import generate_personality_pdf

router = APIRouter(prefix="/personality", tags=["Personality"])


@router.get("/types")
async def list_types() -> list:
    return personality_service.list_personality_assessments()


@router.get("/history/me")
async def my_personality_history(
    page: int = 1,
    page_size: int = 15,
    user: dict = Depends(get_current_user),
) -> dict:
    db = get_database()
    return await paginate_collection(
        db["personality_profiles"],
        {"user_id": str(user["_id"])},
        page=page,
        page_size=page_size,
        sort=[("created_at", -1)],
    )


@router.post("/start", response_model=PersonalitySessionResponse)
async def start_personality(
    payload: StartPersonalityRequest,
    user: dict = Depends(get_current_user),
) -> PersonalitySessionResponse:
    return await personality_service.start_personality_session(
        user,
        payload.assessment_type,
        scale_points=payload.scale_points,
        share_code=payload.share_code,
    )


@router.get("/{session_id}", response_model=PersonalitySessionResponse)
async def get_personality_session(
    session_id: str,
    user: dict = Depends(get_current_user),
) -> PersonalitySessionResponse:
    return await personality_service.get_personality_session(session_id, user)


@router.put("/{session_id}/responses")
async def save_response(
    session_id: str,
    payload: SavePersonalityResponseRequest,
    user: dict = Depends(get_current_user),
) -> dict:
    return await personality_service.save_personality_response(session_id, user, payload)


@router.post("/{session_id}/submit", response_model=PersonalityProfileResponse)
async def submit_personality(
    session_id: str,
    user: dict = Depends(get_current_user),
) -> PersonalityProfileResponse:
    return await personality_service.submit_personality_assessment(session_id, user)


@router.get("/{session_id}/profile", response_model=PersonalityProfileResponse)
async def get_profile(
    session_id: str,
    user: dict = Depends(get_current_user),
) -> PersonalityProfileResponse:
    return await personality_service.get_personality_profile(session_id, user)


@router.get("/{session_id}/profile/pdf")
async def download_profile_pdf(session_id: str, user: dict = Depends(get_current_user)) -> Response:
    profile = await personality_service.get_personality_profile(session_id, user)
    pdf_bytes = generate_personality_pdf(profile, user_name=user["full_name"])
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="quizverse_personality_{session_id}.pdf"'},
    )
