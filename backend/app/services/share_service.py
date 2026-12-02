"""Business logic for shareable examination links, custom question bundles, and public candidate previews."""

from datetime import datetime, timedelta, timezone
import secrets
from typing import Any, Dict, List, Optional
from bson import ObjectId
from fastapi import HTTPException, status

from app.core.config import get_settings
from app.core.database import get_database
from app.repositories.base import oid, serialize_doc
from app.schemas.assessment import ProctoringPolicyConfig
from app.schemas.common import PERSONALITY_ASSESSMENT_TYPES
from app.schemas.shares import ShareCreateRequest, SharePublicPreviewResponse, ShareRecordResponse
from app.security.sanitizer import escape_regex_query, sanitize_text


def _strict_share_policy(policy: Optional[ProctoringPolicyConfig], exam_mode: str) -> ProctoringPolicyConfig:
    if policy is not None:
        return policy
    is_practice = exam_mode == "practice"
    return ProctoringPolicyConfig(
        enabled=not is_practice,
        webcam_required=not is_practice,
        require_camera_presence=not is_practice,
        audio_monitoring_required=not is_practice,
        max_audio_warnings=2,
        fullscreen_required=not is_practice,
        auto_submit_on_tab_switch=not is_practice,
        max_camera_warnings=3,
        max_tab_switches=1,
        max_fullscreen_exits=4,
    )


def _to_public_preview(doc: Dict[str, Any]) -> SharePublicPreviewResponse:
    return SharePublicPreviewResponse(
        share_code=doc["share_code"],
        title=doc["title"],
        description=doc.get("description", ""),
        target_kind=doc["target_kind"],
        creator_name=doc.get("creator_name", "QUIZVERSE Host"),
        assessment_id=doc.get("assessment_id"),
        personality_type=doc.get("personality_type"),
        scale_points=int(doc.get("scale_points", 7)),
        category=doc["category"],
        subcategory=doc.get("subcategory"),
        subcategories=list(doc.get("subcategories") or []),
        difficulty=doc.get("difficulty", "mixed"),
        question_count=int(doc.get("question_count", 10)),
        duration_minutes=int(doc.get("duration_minutes", 15)),
        exam_mode=doc.get("exam_mode", "standard"),
        proctoring_policy=ProctoringPolicyConfig(**(doc.get("proctoring_policy") or {})),
        attempts_count=int(doc.get("attempts_count", 0)),
        max_attempts=doc.get("max_attempts"),
        expires_at=doc.get("expires_at"),
        is_active=bool(doc.get("is_active", True)),
        created_at=doc["created_at"],
        preview_topics=list(doc.get("preview_topics") or []),
    )


def _to_record_response(doc: Dict[str, Any]) -> ShareRecordResponse:
    settings = get_settings()
    base = settings.FRONTEND_URL.rstrip("/")
    share_path = f"/invite/{doc['share_code']}"
    pub = _to_public_preview(doc)
    return ShareRecordResponse(
        **pub.model_dump(),
        id=str(doc["_id"]),
        created_by=str(doc["created_by"]),
        share_path=share_path,
        share_url=f"{base}{share_path}",
    )


async def create_shared_link(user: Dict[str, Any], req: ShareCreateRequest) -> ShareRecordResponse:
    db = get_database()
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(days=req.expires_in_days) if req.expires_in_days else None

    title = sanitize_text(req.title, max_length=150)
    description = sanitize_text(req.description or "", max_length=1000)
    category = req.category
    subcategory = sanitize_text(req.subcategory, max_length=100) if req.subcategory else None
    subcategories = [sanitize_text(s, max_length=100) for s in req.subcategories if s.strip()]
    difficulty = req.difficulty.strip().lower()
    question_count = req.question_count
    duration_minutes = req.duration_minutes
    exam_mode = req.exam_mode
    policy = _strict_share_policy(req.proctoring_policy, exam_mode)
    assessment_id: Optional[str] = None
    personality_type: Optional[str] = None
    verified_qids: List[str] = []
    preview_topics: List[str] = []

    if req.target_kind == "assessment_template":
        if not req.assessment_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="assessment_id is required when sharing a template")
        tpl = await db["assessments"].find_one({"_id": oid(req.assessment_id, "assessment_id"), "is_active": True})
        if not tpl:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assessment template not found")
        assessment_id = str(tpl["_id"])
        title = title or tpl["title"]
        description = description or tpl["description"]
        category = tpl["category"]
        subcategories = list(tpl.get("subcategories") or [])
        preview_topics = subcategories[:6]
        difficulty = tpl.get("default_difficulty", "mixed")
        question_count = int(tpl.get("question_count", 12))
        duration_minutes = int(tpl.get("duration_minutes", 15))
        exam_mode = "adaptive" if tpl.get("adaptive_enabled") else "standard"
        policy = ProctoringPolicyConfig(**(tpl.get("proctoring_policy") or {}))

    elif req.target_kind == "personality":
        slug = (req.personality_type or "").strip()
        meta = next((p for p in PERSONALITY_ASSESSMENT_TYPES if p["slug"] == slug), None)
        if not meta:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Unknown personality assessment type")
        personality_type = slug
        category = "personality"
        title = title or meta["title"]
        description = description or meta["description"]
        preview_topics = list(meta["dimensions"])
        question_count = 12
        duration_minutes = 10
        exam_mode = "standard"
        policy = ProctoringPolicyConfig(
            enabled=False,
            webcam_required=False,
            require_camera_presence=False,
            audio_monitoring_required=False,
            fullscreen_required=False,
            auto_submit_on_tab_switch=False,
        )

    elif req.target_kind == "question_set":
        raw_ids = [qid.strip() for qid in req.question_ids if ObjectId.is_valid(qid.strip())]
        if not raw_ids:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Select at least one verified question to share")
        q_docs = await db["questions"].find(
            {"_id": {"$in": [ObjectId(qid) for qid in raw_ids]}, "validation_status": "verified", "is_active": True}
        ).to_list(length=len(raw_ids))
        if not q_docs:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No valid verified questions found for selection")
        verified_qids = [str(q["_id"]) for q in q_docs]
        question_count = len(verified_qids)
        cats = {q["category"] for q in q_docs}
        category = next(iter(cats)) if len(cats) == 1 else "general_knowledge"
        preview_topics = sorted({q["subcategory"] for q in q_docs})[:8]

    else:
        # custom_exam criteria
        if category == "personality":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Use target_kind='personality' for personality tests")
        if subcategory:
            preview_topics = [subcategory]
        elif subcategories:
            preview_topics = subcategories[:6]
        else:
            preview_topics = ["Balanced Domain Mix"]

    # Generate concise readable share code
    share_code = secrets.token_urlsafe(7).replace("-", "x").replace("_", "y")[:10]
    doc = {
        "share_code": share_code,
        "title": title,
        "description": description or f"Shared {category.replace('_', ' ')} assessment link prepared for candidate evaluation.",
        "target_kind": req.target_kind,
        "assessment_id": assessment_id,
        "personality_type": personality_type,
        "scale_points": int(req.scale_points),
        "question_ids": verified_qids,
        "category": category,
        "subcategory": subcategory,
        "subcategories": subcategories,
        "difficulty": difficulty,
        "question_count": question_count,
        "duration_minutes": duration_minutes,
        "exam_mode": exam_mode,
        "proctoring_policy": policy.model_dump(),
        "preview_topics": preview_topics,
        "attempts_count": 0,
        "max_attempts": req.max_attempts,
        "expires_at": expires_at,
        "is_active": True,
        "created_by": str(user["_id"]),
        "creator_name": user.get("full_name") or "QUIZVERSE Host",
        "created_at": now,
    }
    res = await db["shared_links"].insert_one(doc)
    doc["_id"] = res.inserted_id
    return _to_record_response(doc)


async def get_public_share_preview(share_code: str) -> SharePublicPreviewResponse:
    db = get_database()
    doc = await db["shared_links"].find_one({"share_code": share_code.strip(), "is_active": True})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shared examination link not found or revoked")
    now = datetime.now(timezone.utc)
    exp = doc.get("expires_at")
    if exp:
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if now > exp:
            raise HTTPException(status_code=status.HTTP_410_GONE, detail="This shared examination link has expired")
    return _to_public_preview(doc)


async def list_my_shared_links(user: Dict[str, Any]) -> List[ShareRecordResponse]:
    db = get_database()
    query = {} if user.get("role") == "admin" else {"created_by": str(user["_id"])}
    docs = await db["shared_links"].find(query).sort("created_at", -1).limit(50).to_list(length=50)
    return [_to_record_response(d) for d in docs]


async def revoke_shared_link(share_code: str, user: Dict[str, Any]) -> Dict[str, Any]:
    db = get_database()
    doc = await db["shared_links"].find_one({"share_code": share_code.strip()})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Share link not found")
    if doc["created_by"] != str(user["_id"]) and user.get("role") != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the link creator or an admin can revoke this link")
    await db["shared_links"].update_one({"_id": doc["_id"]}, {"$set": {"is_active": False}})
    return {"revoked": True, "share_code": share_code.strip()}


async def list_picker_questions(
    category: Optional[str] = None,
    subcategory: Optional[str] = None,
    search: Optional[str] = None,
    page: int = 1,
    page_size: int = 20,
) -> Dict[str, Any]:
    """Return sanitized verified question summaries (NEVER correct_answer or explanation) for sharing bundles."""
    db = get_database()
    query: Dict[str, Any] = {"validation_status": "verified", "is_active": True}
    if category in {"general_knowledge", "iq_reasoning"}:
        query["category"] = category
    if subcategory:
        query["subcategory"] = subcategory
    if search:
        query["statement"] = {"$regex": escape_regex_query(search), "$options": "i"}

    page = max(1, page)
    page_size = max(1, min(page_size, 50))
    total = await db["questions"].count_documents(query)
    projection = {
        "statement": 1,
        "category": 1,
        "subcategory": 1,
        "difficulty": 1,
        "question_type": 1,
    }
    raw_items = (
        await db["questions"]
        .find(query, projection)
        .sort("created_at", -1)
        .skip((page - 1) * page_size)
        .limit(page_size)
        .to_list(length=page_size)
    )
    items = [serialize_doc(doc) for doc in raw_items]
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
    }
