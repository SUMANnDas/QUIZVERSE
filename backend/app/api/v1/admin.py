"""Administrator-only endpoints: user management, question management, assessments, proctoring review, audit logs, and settings."""

from datetime import datetime, timezone
import json
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status

from app.api.deps import require_admin
from app.core.config import get_settings
from app.core.database import get_database
from app.middleware.security import client_ip
from app.repositories.base import oid, paginate_collection, serialize_doc
from app.schemas.admin import AdminUserRoleUpdate, AdminUserStatusUpdate, SystemSettingsUpdate
from app.schemas.assessment import AssessmentCreate, AssessmentUpdate
from app.schemas.common import MessageResponse
from app.schemas.proctoring import ProctoringReviewDecisionRequest
from app.schemas.question import (
    ExternalSyncRequest,
    QuestionCreate,
    QuestionImportResult,
    QuestionUpdate,
    QuestionValidationAction,
)
from app.security.sanitizer import UnsafeInputError, assert_no_nosql_injection, escape_regex_query
from app.services import analytics_service, proctoring_service, question_service
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/admin", tags=["Administration"], dependencies=[Depends(require_admin)])


@router.get("/analytics")
async def admin_analytics() -> dict:
    return await analytics_service.get_admin_analytics()


# ---------------- User Management ----------------
@router.get("/users")
async def list_users(
    search: Optional[str] = None,
    role: Optional[str] = None,
    status_filter: Optional[str] = None,
    page: int = 1,
    page_size: int = 20,
) -> dict:
    db = get_database()
    query: Dict[str, Any] = {}
    if role:
        query["role"] = role
    if status_filter:
        query["status"] = status_filter
    if search:
        esc = escape_regex_query(search)
        query["$or"] = [
            {"email": {"$regex": esc, "$options": "i"}},
            {"full_name": {"$regex": esc, "$options": "i"}},
        ]
    res = await paginate_collection(db["users"], query, page=page, page_size=page_size, sort=[("created_at", -1)])
    # Strip password hashes and secret token digests before returning
    for u in res["items"]:
        for secret_field in ("password_hash", "verification_token_hash", "password_reset_token_hash"):
            u.pop(secret_field, None)
    return res


@router.patch("/users/{user_id}/status")
async def update_user_status(
    user_id: str,
    payload: AdminUserStatusUpdate,
    request: Request,
    admin_user: dict = Depends(require_admin),
) -> dict:
    db = get_database()
    if user_id == str(admin_user["_id"]) and payload.status == "suspended":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Administrators cannot suspend their own account")
    u_oid = oid(user_id, "user_id")
    res = await db["users"].update_one({"_id": u_oid}, {"$set": {"status": payload.status, "updated_at": datetime.now(timezone.utc)}})
    if res.matched_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if payload.status == "suspended":
        await db["refresh_tokens"].update_many({"user_id": user_id}, {"$set": {"revoked": True}})

    await record_audit_log(
        actor_id=str(admin_user["_id"]),
        actor_email=admin_user["email"],
        action=f"user_status_{payload.status}",
        target_type="user",
        target_id=user_id,
        details={"reason": payload.reason},
        ip_address=client_ip(request),
    )
    updated = await db["users"].find_one({"_id": u_oid}, {"password_hash": 0, "verification_token_hash": 0, "password_reset_token_hash": 0})
    return serialize_doc(updated)


@router.patch("/users/{user_id}/role")
async def update_user_role(
    user_id: str,
    payload: AdminUserRoleUpdate,
    request: Request,
    admin_user: dict = Depends(require_admin),
) -> dict:
    db = get_database()
    if user_id == str(admin_user["_id"]) and payload.role != "admin":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot remove your own administrator role")
    u_oid = oid(user_id, "user_id")
    res = await db["users"].update_one({"_id": u_oid}, {"$set": {"role": payload.role, "updated_at": datetime.now(timezone.utc)}})
    if res.matched_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    await db["refresh_tokens"].update_many({"user_id": user_id}, {"$set": {"revoked": True}})
    await record_audit_log(
        actor_id=str(admin_user["_id"]),
        actor_email=admin_user["email"],
        action="user_role_changed",
        target_type="user",
        target_id=user_id,
        details={"new_role": payload.role},
        ip_address=client_ip(request),
    )
    updated = await db["users"].find_one({"_id": u_oid}, {"password_hash": 0, "verification_token_hash": 0, "password_reset_token_hash": 0})
    return serialize_doc(updated)


@router.get("/users/{user_id}/history")
async def get_user_history(user_id: str) -> dict:
    db = get_database()
    exams = await db["examination_results"].find({"user_id": user_id}).sort("submitted_at", -1).limit(30).to_list(length=30)
    profiles = await db["personality_profiles"].find({"user_id": user_id}).sort("created_at", -1).limit(20).to_list(length=20)
    return {
        "examination_results": [serialize_doc(e) for e in exams],
        "personality_profiles": [serialize_doc(p) for p in profiles],
    }


# ---------------- Question Management ----------------
@router.get("/questions")
async def admin_list_questions(
    category: Optional[str] = None,
    subcategory: Optional[str] = None,
    difficulty: Optional[str] = None,
    question_type: Optional[str] = None,
    validation_status: Optional[str] = None,
    search: Optional[str] = None,
    page: int = 1,
    page_size: int = 20,
) -> dict:
    return await question_service.list_questions_admin(
        category=category,
        subcategory=subcategory,
        difficulty=difficulty,
        question_type=question_type,
        validation_status=validation_status,
        search=search,
        page=page,
        page_size=page_size,
    )


@router.post("/questions", status_code=status.HTTP_201_CREATED)
async def admin_create_question(
    payload: QuestionCreate,
    request: Request,
    admin_user: dict = Depends(require_admin),
) -> dict:
    created = await question_service.create_question(payload, is_seed=False)
    await record_audit_log(
        actor_id=str(admin_user["_id"]),
        actor_email=admin_user["email"],
        action="question_created",
        target_type="question",
        target_id=created["id"],
        ip_address=client_ip(request),
    )
    return created


@router.put("/questions/{question_id}")
async def admin_update_question(
    question_id: str,
    payload: QuestionUpdate,
    request: Request,
    admin_user: dict = Depends(require_admin),
) -> dict:
    updated = await question_service.update_question(question_id, payload)
    await record_audit_log(
        actor_id=str(admin_user["_id"]),
        actor_email=admin_user["email"],
        action="question_updated",
        target_type="question",
        target_id=question_id,
        ip_address=client_ip(request),
    )
    return updated


@router.delete("/questions/{question_id}", response_model=MessageResponse)
async def admin_delete_question(
    question_id: str,
    request: Request,
    admin_user: dict = Depends(require_admin),
) -> MessageResponse:
    res = await question_service.delete_question(question_id)
    await record_audit_log(
        actor_id=str(admin_user["_id"]),
        actor_email=admin_user["email"],
        action="question_deleted",
        target_type="question",
        target_id=question_id,
        ip_address=client_ip(request),
    )
    return MessageResponse(**res)


@router.patch("/questions/{question_id}/validate")
async def admin_validate_question(
    question_id: str,
    payload: QuestionValidationAction,
    request: Request,
    admin_user: dict = Depends(require_admin),
) -> dict:
    updated = await question_service.update_question(
        question_id,
        QuestionUpdate(validation_status=payload.validation_status),
    )
    await record_audit_log(
        actor_id=str(admin_user["_id"]),
        actor_email=admin_user["email"],
        action=f"question_validation_{payload.validation_status}",
        target_type="question",
        target_id=question_id,
        details={"notes": payload.notes},
        ip_address=client_ip(request),
    )
    return updated


@router.post("/questions/import", response_model=QuestionImportResult)
async def admin_import_questions(
    request: Request,
    file: Optional[UploadFile] = File(default=None),
    admin_user: dict = Depends(require_admin),
) -> QuestionImportResult:
    settings = get_settings()
    records: List[Dict[str, Any]] = []
    source_label = "admin_import"

    if file is not None:
        raw_bytes = await file.read(settings.MAX_UPLOAD_BYTES + 1)
        if len(raw_bytes) > settings.MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="Uploaded file exceeds max upload limit")
        text = raw_bytes.decode("utf-8", errors="replace")
        filename = (file.filename or "").lower()
        if filename.endswith(".csv"):
            records = question_service.parse_csv_questions(text)
            source_label = "csv_upload"
        else:
            try:
                parsed = json.loads(text)
                assert_no_nosql_injection(parsed)
            except (json.JSONDecodeError, UnsafeInputError) as exc:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid uploaded JSON dataset: {exc}") from exc
            records = parsed if isinstance(parsed, list) else parsed.get("questions", [])
            source_label = "json_upload"
    else:
        body = await request.json()
        records = body if isinstance(body, list) else body.get("questions", [])
        source_label = "json_api_import"

    result = await question_service.import_question_records(records, source_label=source_label, is_seed=False)
    await record_audit_log(
        actor_id=str(admin_user["_id"]),
        actor_email=admin_user["email"],
        action="questions_imported",
        target_type="question_batch",
        target_id=source_label,
        details=result.model_dump(),
        ip_address=client_ip(request),
    )
    return result


@router.post("/questions/sync", response_model=QuestionImportResult)
async def admin_sync_external(
    payload: ExternalSyncRequest,
    request: Request,
    admin_user: dict = Depends(require_admin),
) -> QuestionImportResult:
    res = await question_service.sync_external_questions(payload)
    await record_audit_log(
        actor_id=str(admin_user["_id"]),
        actor_email=admin_user["email"],
        action="questions_synced",
        target_type="question_source",
        target_id=payload.provider,
        details=res.model_dump(),
        ip_address=client_ip(request),
    )
    return res


# ---------------- Assessment Management ----------------
@router.get("/assessments")
async def admin_list_assessments() -> list:
    db = get_database()
    docs = await db["assessments"].find({}).sort("created_at", -1).limit(100).to_list(length=100)
    return [serialize_doc(d) for d in docs]


@router.post("/assessments", status_code=status.HTTP_201_CREATED)
async def admin_create_assessment(
    payload: AssessmentCreate,
    request: Request,
    admin_user: dict = Depends(require_admin),
) -> dict:
    db = get_database()
    existing = await db["assessments"].find_one({"slug": payload.slug})
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Assessment slug already exists")
    now = datetime.now(timezone.utc)
    doc = {**payload.model_dump(), "is_seed": False, "created_at": now, "updated_at": now}
    res = await db["assessments"].insert_one(doc)
    created = await db["assessments"].find_one({"_id": res.inserted_id})
    await record_audit_log(
        actor_id=str(admin_user["_id"]),
        actor_email=admin_user["email"],
        action="assessment_created",
        target_type="assessment",
        target_id=str(res.inserted_id),
        ip_address=client_ip(request),
    )
    return serialize_doc(created)


@router.put("/assessments/{assessment_id}")
async def admin_update_assessment(
    assessment_id: str,
    payload: AssessmentUpdate,
    request: Request,
    admin_user: dict = Depends(require_admin),
) -> dict:
    db = get_database()
    a_oid = oid(assessment_id, "assessment_id")
    updates = payload.model_dump(exclude_none=True)
    updates["updated_at"] = datetime.now(timezone.utc)
    res = await db["assessments"].update_one({"_id": a_oid}, {"$set": updates})
    if res.matched_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assessment not found")
    updated = await db["assessments"].find_one({"_id": a_oid})
    await record_audit_log(
        actor_id=str(admin_user["_id"]),
        actor_email=admin_user["email"],
        action="assessment_updated",
        target_type="assessment",
        target_id=assessment_id,
        ip_address=client_ip(request),
    )
    return serialize_doc(updated)


@router.delete("/assessments/{assessment_id}", response_model=MessageResponse)
async def admin_delete_assessment(
    assessment_id: str,
    request: Request,
    admin_user: dict = Depends(require_admin),
) -> MessageResponse:
    db = get_database()
    res = await db["assessments"].delete_one({"_id": oid(assessment_id, "assessment_id")})
    if res.deleted_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assessment not found")
    await record_audit_log(
        actor_id=str(admin_user["_id"]),
        actor_email=admin_user["email"],
        action="assessment_deleted",
        target_type="assessment",
        target_id=assessment_id,
        ip_address=client_ip(request),
    )
    return MessageResponse(message="Assessment deleted")


# ---------------- Proctoring & Audit Management ----------------
@router.get("/proctoring/sessions")
async def admin_list_proctoring(status_filter: Optional[str] = None) -> list:
    return await proctoring_service.list_proctoring_sessions_admin(status_filter=status_filter)


@router.post("/proctoring/sessions/{proctor_id}/review")
async def admin_review_proctoring(
    proctor_id: str,
    payload: ProctoringReviewDecisionRequest,
    admin_user: dict = Depends(require_admin),
) -> dict:
    return await proctoring_service.admin_review_proctoring_session(proctor_id, admin_user, payload)


@router.get("/audit-logs")
async def admin_list_audit_logs(page: int = 1, page_size: int = 30) -> dict:
    db = get_database()
    return await paginate_collection(db["audit_logs"], {}, page=page, page_size=page_size, sort=[("created_at", -1)])


@router.get("/settings")
async def admin_get_settings() -> dict:
    db = get_database()
    doc = await db["system_settings"].find_one({"key": "global"})
    return serialize_doc(doc) or {}


@router.put("/settings")
async def admin_update_settings(
    payload: SystemSettingsUpdate,
    request: Request,
    admin_user: dict = Depends(require_admin),
) -> dict:
    db = get_database()
    updates = payload.model_dump(exclude_none=True)
    updates["updated_at"] = datetime.now(timezone.utc)
    await db["system_settings"].update_one({"key": "global"}, {"$set": updates}, upsert=True)
    await record_audit_log(
        actor_id=str(admin_user["_id"]),
        actor_email=admin_user["email"],
        action="system_settings_updated",
        target_type="system_settings",
        target_id="global",
        details=updates,
        ip_address=client_ip(request),
    )
    updated = await db["system_settings"].find_one({"key": "global"})
    return serialize_doc(updated)
