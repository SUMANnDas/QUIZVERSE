"""Examination execution, answer autosave, submission, history, and PDF export endpoints."""

from fastapi import APIRouter, Depends, Response

from app.api.deps import default_rate_limit, get_current_user, proctor_rate_limit
from app.core.database import get_database
from app.repositories.base import paginate_collection
from app.schemas.assessment import (
    ExamResultResponse,
    ExamSessionStateResponse,
    SaveAnswerRequest,
    SaveAnswerResponse,
    StartExamRequest,
    SubmitExamRequest,
)
from app.services import exam_service
from app.services.pdf_service import generate_exam_result_pdf

router = APIRouter(prefix="/exams", tags=["Examinations"])


@router.post("/start", response_model=ExamSessionStateResponse, dependencies=[Depends(default_rate_limit)])
async def start_exam(payload: StartExamRequest, user: dict = Depends(get_current_user)) -> ExamSessionStateResponse:
    return await exam_service.start_exam_session(user, payload)


@router.get("/history/me")
async def get_my_exam_history(
    page: int = 1,
    page_size: int = 15,
    user: dict = Depends(get_current_user),
) -> dict:
    db = get_database()
    return await paginate_collection(
        db["examination_results"],
        {"user_id": str(user["_id"])},
        page=page,
        page_size=page_size,
        sort=[("submitted_at", -1)],
        projection={"question_breakdown": 0},
    )


@router.get("/{session_id}", response_model=ExamSessionStateResponse)
async def get_exam_session(session_id: str, user: dict = Depends(get_current_user)) -> ExamSessionStateResponse:
    return await exam_service.get_exam_session_state(session_id, user)


@router.put("/{session_id}/answers", response_model=SaveAnswerResponse, dependencies=[Depends(proctor_rate_limit)])
async def save_answer(
    session_id: str,
    payload: SaveAnswerRequest,
    user: dict = Depends(get_current_user),
) -> SaveAnswerResponse:
    return await exam_service.save_exam_answer(session_id, user, payload)


@router.post("/{session_id}/submit", response_model=ExamResultResponse, dependencies=[Depends(default_rate_limit)])
async def submit_exam(
    session_id: str,
    payload: SubmitExamRequest = SubmitExamRequest(),
    user: dict = Depends(get_current_user),
) -> ExamResultResponse:
    return await exam_service.finalize_exam_session(session_id, user, payload)


@router.get("/{session_id}/result", response_model=ExamResultResponse)
async def get_result(session_id: str, user: dict = Depends(get_current_user)) -> ExamResultResponse:
    return await exam_service.get_exam_result(session_id, user)


@router.get("/{session_id}/result/pdf", dependencies=[Depends(default_rate_limit)])
async def download_result_pdf(session_id: str, user: dict = Depends(get_current_user)) -> Response:
    result = await exam_service.get_exam_result(session_id, user)
    pdf_bytes = generate_exam_result_pdf(result, user_name=user["full_name"])
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="quizverse_result_{session_id}.pdf"'},
    )
