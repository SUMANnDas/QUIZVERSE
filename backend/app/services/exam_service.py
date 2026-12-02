"""Secure server-controlled Examination Engine with adaptive difficulty, randomization, and scoring."""

from datetime import datetime, timedelta, timezone
import random
from typing import Any, Dict, List, Optional, Tuple
from bson import ObjectId
from fastapi import HTTPException, status

from app.core.database import get_database
from app.repositories.base import oid
from app.schemas.assessment import (
    AnswerRecordState,
    CategoryMetric,
    DifficultyDistribution,
    ExamResultResponse,
    ExamSessionStateResponse,
    ProctoringPolicyConfig,
    QuestionBreakdownItem,
    SaveAnswerRequest,
    SaveAnswerResponse,
    StartExamRequest,
    SubmitExamRequest,
)
from app.schemas.question import QuestionOptionSchema, QuestionPublicForExam
from app.security.jwt_tokens import verify_camera_check_token
from app.services.audit_service import create_notification
from app.services.proctoring_service import clear_exam_proctoring_cache, ensure_proctoring_session

DIFFICULTY_WEIGHTS: Dict[str, float] = {
    "easy": 1.0,
    "medium": 1.35,
    "hard": 1.75,
    "expert": 2.0,
}

DIFFICULTY_ORDER = ["easy", "medium", "hard"]


def _build_public_question(q_doc: Dict[str, Any], option_order: Optional[List[str]] = None) -> QuestionPublicForExam:
    raw_opts = q_doc.get("options", [])
    if option_order and raw_opts:
        by_id = {o["id"]: o for o in raw_opts}
        ordered_opts = [by_id[oid_] for oid_ in option_order if oid_ in by_id]
        # Append any remaining options defensively
        for o in raw_opts:
            if o["id"] not in option_order:
                ordered_opts.append(o)
    else:
        ordered_opts = raw_opts

    return QuestionPublicForExam(
        question_id=str(q_doc["_id"]),
        statement=q_doc["statement"],
        category=q_doc["category"],
        subcategory=q_doc["subcategory"],
        difficulty=q_doc["difficulty"],
        question_type=q_doc["question_type"],
        options=[QuestionOptionSchema(**o) for o in ordered_opts],
        time_recommendation_sec=q_doc.get("time_recommendation_sec", 60),
        image_data_url=q_doc.get("image_data_url"),
        tags=q_doc.get("tags", []),
    )


def _evaluate_answer(q_doc: Dict[str, Any], user_answer: Any) -> Tuple[bool, bool]:
    """Return (is_correct, is_unanswered) strictly on the server."""
    if user_answer is None or user_answer == "" or user_answer == []:
        return False, True

    qtype = q_doc["question_type"]
    correct = q_doc["correct_answer"]

    if qtype in {"single_choice", "image_based", "logical_puzzle", "true_false"}:
        return str(user_answer).strip().lower() == str(correct).strip().lower(), False

    if qtype == "multiple_select":
        if not isinstance(user_answer, list):
            return False, False
        u_set = {str(x).strip().lower() for x in user_answer}
        c_set = {str(x).strip().lower() for x in (correct if isinstance(correct, list) else [correct])}
        return u_set == c_set, False

    if qtype == "numerical":
        try:
            u_num = float(user_answer)
            c_num = float(correct)
            tol = float(q_doc.get("numerical_tolerance", 0.01))
            return abs(u_num - c_num) <= tol, False
        except (TypeError, ValueError):
            return False, False

    if qtype == "sequence":
        norm_u = str(user_answer).replace(" ", "").lower()
        norm_c = str(correct).replace(" ", "").lower()
        return norm_u == norm_c, False

    return str(user_answer).strip().lower() == str(correct).strip().lower(), False


async def _fetch_candidate_questions(
    category: str,
    subcategory: Optional[str],
    difficulty: Optional[str],
    limit: int = 250,
    subcategories: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    db = get_database()
    query: Dict[str, Any] = {
        "category": category,
        "validation_status": "verified",
        "is_active": True,
    }
    if subcategory and subcategory.lower() != "all":
        query["subcategory"] = subcategory
    elif subcategories:
        query["subcategory"] = {"$in": subcategories}
    if difficulty and difficulty.lower() not in {"mixed", "all", "adaptive"}:
        query["difficulty"] = difficulty.lower()

    docs = await db["questions"].find(query).limit(limit).to_list(length=limit)
    # If subcategory-specific pool is empty/small, broaden to category while keeping validation_status=verified
    if not docs and ("subcategory" in query):
        query.pop("subcategory", None)
        docs = await db["questions"].find(query).limit(limit).to_list(length=limit)
    return docs


def _select_standard_questions(
    candidates: List[Dict[str, Any]],
    count: int,
    difficulty: str,
    dist: DifficultyDistribution,
) -> List[Dict[str, Any]]:
    rng = random.SystemRandom()
    if difficulty.lower() not in {"mixed", "all"}:
        exact = [q for q in candidates if q["difficulty"] == difficulty.lower()]
        others = [q for q in candidates if q["difficulty"] != difficulty.lower()]
        rng.shuffle(exact)
        rng.shuffle(others)
        return (exact + others)[:count]

    by_diff: Dict[str, List[Dict[str, Any]]] = {"easy": [], "medium": [], "hard": []}
    for q in candidates:
        bucket = q["difficulty"] if q["difficulty"] in by_diff else "medium"
        by_diff[bucket].append(q)
    for bucket in by_diff.values():
        rng.shuffle(bucket)

    targets = {
        "easy": round(count * dist.easy / 100),
        "medium": round(count * dist.medium / 100),
        "hard": round(count * dist.hard / 100),
    }
    selected: List[Dict[str, Any]] = []
    used_ids = set()

    for level, n in targets.items():
        take = by_diff[level][:n]
        for q in take:
            selected.append(q)
            used_ids.add(q["_id"])

    # Fill remainder if rounding or uneven pools leave slots open
    if len(selected) < count:
        leftover = [q for q in candidates if q["_id"] not in used_ids]
        rng.shuffle(leftover)
        selected.extend(leftover[: count - len(selected)])

    selected = selected[:count]
    rng.shuffle(selected)
    return selected


def _build_option_orders(questions: List[Dict[str, Any]]) -> Dict[str, List[str]]:
    rng = random.SystemRandom()
    orders: Dict[str, List[str]] = {}
    for q in questions:
        opts = q.get("options", [])
        if opts and q.get("question_type") != "true_false":
            ids = [o["id"] for o in opts]
            rng.shuffle(ids)
            orders[str(q["_id"])] = ids
    return orders


async def start_exam_session(user: Dict[str, Any], req: StartExamRequest) -> ExamSessionStateResponse:
    db = get_database()
    user_id = str(user["_id"])
    now = datetime.now(timezone.utc)

    settings_doc = await db["system_settings"].find_one({"key": "global"}) or {}
    single_session_enforced = settings_doc.get("single_active_session", True)

    if single_session_enforced:
        existing_active = await db["examination_sessions"].find_one(
            {"user_id": user_id, "status": "in_progress"}
        )
        if existing_active:
            exp = existing_active["expires_at"]
            if exp.tzinfo is None:
                exp = exp.replace(tzinfo=timezone.utc)
            if exp > now:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail={
                        "message": "An examination session is already in progress. Resume or submit it before starting another.",
                        "active_session_id": str(existing_active["_id"]),
                    },
                )
            # Expire stale active session cleanly before starting a new one
            await finalize_exam_session(str(existing_active["_id"]), user, SubmitExamRequest(auto_submitted=True, reason="expired_before_new_session"))

    # Resolve saved assessment configuration or shared invite link if provided
    assessment_title = f"{req.category.replace('_', ' ').title()} Assessment"
    dist = DifficultyDistribution()
    policy = ProctoringPolicyConfig()
    show_explanations = True
    duration_minutes = req.duration_minutes
    question_count = req.question_count
    exam_mode = req.exam_mode
    category = req.category
    subcategory = req.subcategory
    subcategories: Optional[List[str]] = None
    effective_difficulty = req.difficulty
    resolved_assessment_id = req.assessment_id
    fixed_question_ids: Optional[List[str]] = None

    if req.share_code:
        share_doc = await db["shared_links"].find_one({"share_code": req.share_code.strip(), "is_active": True})
        if not share_doc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shared examination link not found or inactive")
        exp_at = share_doc.get("expires_at")
        if exp_at:
            if exp_at.tzinfo is None:
                exp_at = exp_at.replace(tzinfo=timezone.utc)
            if now > exp_at:
                raise HTTPException(status_code=status.HTTP_410_GONE, detail="This shared examination link has expired")
        max_att = share_doc.get("max_attempts")
        if max_att is not None and int(share_doc.get("attempts_count", 0)) >= int(max_att):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Maximum attempt limit reached for this shared link")
        if share_doc.get("target_kind") == "personality":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="This share link is for a personality assessment")

        assessment_title = share_doc.get("title") or assessment_title
        if share_doc.get("assessment_id"):
            resolved_assessment_id = str(share_doc["assessment_id"])
        else:
            category = share_doc.get("category", category)
            subcategory = share_doc.get("subcategory")
            subcategories = list(share_doc.get("subcategories") or []) or None
            effective_difficulty = share_doc.get("difficulty", "mixed")
            question_count = int(share_doc.get("question_count", question_count))
            duration_minutes = int(share_doc.get("duration_minutes", duration_minutes))
            exam_mode = share_doc.get("exam_mode", exam_mode)
            if share_doc.get("proctoring_policy"):
                policy = ProctoringPolicyConfig(**share_doc["proctoring_policy"])
            if share_doc.get("question_ids"):
                fixed_question_ids = [str(qid) for qid in share_doc["question_ids"]]
                question_count = len(fixed_question_ids)

    if resolved_assessment_id:
        assess_doc = await db["assessments"].find_one({"_id": oid(resolved_assessment_id, "assessment_id"), "is_active": True})
        if not assess_doc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assessment template not found")
        if assess_doc["category"] == "personality":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Use the personality endpoint for personality assessments")

        avail_from = assess_doc.get("available_from")
        avail_until = assess_doc.get("available_until")
        if avail_from:
            if avail_from.tzinfo is None:
                avail_from = avail_from.replace(tzinfo=timezone.utc)
            if now < avail_from:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This assessment is not yet open")
        if avail_until:
            if avail_until.tzinfo is None:
                avail_until = avail_until.replace(tzinfo=timezone.utc)
            if now > avail_until:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This assessment availability window has ended")

        assessment_title = assess_doc["title"]
        category = assess_doc["category"]
        subcategory = None
        if assess_doc.get("subcategories"):
            subcategories = list(assess_doc["subcategories"])
        duration_minutes = assess_doc.get("duration_minutes", duration_minutes)
        question_count = assess_doc.get("question_count", question_count)
        effective_difficulty = assess_doc.get("default_difficulty", "mixed")
        dist = DifficultyDistribution(**assess_doc.get("difficulty_distribution", {}))
        policy = ProctoringPolicyConfig(**assess_doc.get("proctoring_policy", {}))
        show_explanations = assess_doc.get("show_explanations_on_submit", True)
        exam_mode = "adaptive" if assess_doc.get("adaptive_enabled") else "standard"

    if policy.desktop_only and req.client_device_type != "desktop":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator policy requires a desktop browser for this proctored examination.",
        )

    if policy.webcam_required and not (
        req.proctoring_consent and req.webcam_enabled and verify_camera_check_token(req.camera_check_token or "", user_id)
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Live webcam face verification, audio readiness check, and explicit monitoring consent are required before starting.",
        )

    if fixed_question_ids:
        q_oids = [ObjectId(qid) for qid in fixed_question_ids if ObjectId.is_valid(qid)]
        candidates = await db["questions"].find({"_id": {"$in": q_oids}, "is_active": True}).to_list(length=len(q_oids))
    else:
        candidates = await _fetch_candidate_questions(
            category=category,
            subcategory=subcategory,
            difficulty=None if exam_mode == "adaptive" else effective_difficulty,
            limit=250,
            subcategories=subcategories,
        )
    if not candidates:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No verified questions available for this configuration")

    rng = random.SystemRandom()
    actual_total = min(question_count, len(candidates))

    if fixed_question_ids:
        selected_docs = list(candidates)
        rng.shuffle(selected_docs)
        selected_ids = [str(q["_id"]) for q in selected_docs]
        pools = {"easy": [], "medium": [], "hard": []}
        option_orders = _build_option_orders(selected_docs)
        current_difficulty = effective_difficulty.lower()
    elif exam_mode == "adaptive":
        pools: Dict[str, List[str]] = {"easy": [], "medium": [], "hard": []}
        for q in candidates:
            lvl = q["difficulty"] if q["difficulty"] in pools else "medium"
            pools[lvl].append(str(q["_id"]))
        for lst in pools.values():
            rng.shuffle(lst)

        start_lvl = effective_difficulty.lower() if effective_difficulty.lower() in DIFFICULTY_ORDER else "medium"
        first_id = None
        for probe in [start_lvl, "medium", "easy", "hard"]:
            if pools[probe]:
                first_id = pools[probe].pop(0)
                start_lvl = probe
                break
        if not first_id:
            raise HTTPException(status_code=400, detail="Insufficient questions for adaptive mode")

        selected_docs = [next(q for q in candidates if str(q["_id"]) == first_id)]
        selected_ids = [first_id]
        option_orders = _build_option_orders(candidates)
        current_difficulty = start_lvl
    else:
        selected_docs = _select_standard_questions(candidates, actual_total, effective_difficulty, dist)
        selected_ids = [str(q["_id"]) for q in selected_docs]
        pools = {"easy": [], "medium": [], "hard": []}
        option_orders = _build_option_orders(selected_docs)
        current_difficulty = effective_difficulty.lower()

    if req.share_code:
        await db["shared_links"].update_one({"share_code": req.share_code.strip()}, {"$inc": {"attempts_count": 1}})

    expires_at = now + timedelta(minutes=duration_minutes)
    import secrets

    session_token = secrets.token_urlsafe(24)
    webcam_on = bool(req.webcam_enabled or policy.webcam_required)
    mic_on = bool(req.mic_enabled)
    session_doc = {
        "session_token": session_token,
        "user_id": user_id,
        "assessment_id": resolved_assessment_id,
        "share_code": req.share_code.strip() if req.share_code else None,
        "assessment_title": assessment_title,
        "category": category,
        "subcategory": subcategory,
        "exam_mode": exam_mode,
        "status": "in_progress",
        "started_at": now,
        "expires_at": expires_at,
        "submitted_at": None,
        "total_target_questions": actual_total,
        "question_ids": selected_ids,
        "adaptive_pools": pools,
        "current_difficulty": current_difficulty,
        "option_orders": option_orders,
        "show_explanations_on_submit": show_explanations,
        "proctoring_policy": policy.model_dump(),
        "proctoring_consent": req.proctoring_consent,
        "webcam_enabled": webcam_on,
        "mic_enabled": mic_on,
        "camera_locked": False,
        "camera_lock_reason": None,
        "audio_warning_count": 0,
        "proctoring_session_id": None,
    }
    res = await db["examination_sessions"].insert_one(session_doc)
    session_id = str(res.inserted_id)

    proctor_session_id = None
    if policy.enabled:
        proctor_session_id = await ensure_proctoring_session(
            exam_session_id=session_id,
            user_id=user_id,
            camera_connected=webcam_on,
            consent_granted=req.proctoring_consent,
            assessment_title=assessment_title,
        )
        await db["examination_sessions"].update_one(
            {"_id": res.inserted_id},
            {"$set": {"proctoring_session_id": proctor_session_id}},
        )

    return ExamSessionStateResponse(
        session_id=session_id,
        assessment_title=assessment_title,
        category=category,
        subcategory=subcategory,
        exam_mode=exam_mode,
        status="in_progress",
        started_at=now,
        expires_at=expires_at,
        remaining_seconds=max(0, int((expires_at - now).total_seconds())),
        total_questions=actual_total,
        current_difficulty=current_difficulty,
        proctoring_session_id=proctor_session_id,
        proctoring_policy=policy,
        webcam_enabled=webcam_on,
        mic_enabled=mic_on,
        camera_locked=False,
        camera_lock_reason=None,
        audio_warning_count=0,
        questions=[_build_public_question(q, option_orders.get(str(q["_id"]))) for q in selected_docs],
        answers={},
    )


async def get_exam_session_state(session_id: str, user: Dict[str, Any]) -> ExamSessionStateResponse:
    db = get_database()
    sess_oid = oid(session_id, "session_id")
    sess = await db["examination_sessions"].find_one({"_id": sess_oid})
    if not sess:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Examination session not found")
    if sess["user_id"] != str(user["_id"]) and user.get("role") != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied for this examination session")

    now = datetime.now(timezone.utc)
    exp = sess["expires_at"]
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)

    if sess["status"] == "in_progress" and now >= exp:
        await finalize_exam_session(session_id, user, SubmitExamRequest(auto_submitted=True, reason="timer_expired"))
        sess = await db["examination_sessions"].find_one({"_id": sess_oid})

    q_oids = [ObjectId(qid) for qid in sess["question_ids"]]
    q_docs = await db["questions"].find({"_id": {"$in": q_oids}}).to_list(length=len(q_oids))
    by_id = {str(q["_id"]): q for q in q_docs}
    ordered_questions = [
        _build_public_question(by_id[qid], sess.get("option_orders", {}).get(qid))
        for qid in sess["question_ids"]
        if qid in by_id
    ]

    ans_docs = await db["examination_answers"].find({"session_id": session_id}).to_list(length=500)
    answers_map = {
        a["question_id"]: AnswerRecordState(
            question_id=a["question_id"],
            selected_answer=a.get("selected_answer"),
            marked_for_review=bool(a.get("marked_for_review", False)),
            time_spent_sec=int(a.get("time_spent_sec", 0)),
            saved_at=a.get("saved_at"),
        )
        for a in ans_docs
    }

    return ExamSessionStateResponse(
        session_id=session_id,
        assessment_title=sess["assessment_title"],
        category=sess["category"],
        subcategory=sess.get("subcategory"),
        exam_mode=sess["exam_mode"],
        status=sess["status"],
        started_at=sess["started_at"],
        expires_at=exp,
        remaining_seconds=max(0, int((exp - now).total_seconds())) if sess["status"] == "in_progress" else 0,
        total_questions=sess.get("total_target_questions", len(ordered_questions)),
        current_difficulty=sess.get("current_difficulty", "medium"),
        proctoring_session_id=sess.get("proctoring_session_id"),
        proctoring_policy=ProctoringPolicyConfig(**sess.get("proctoring_policy", {})),
        webcam_enabled=bool(sess.get("webcam_enabled", False)),
        mic_enabled=bool(sess.get("mic_enabled", False)),
        camera_locked=bool(sess.get("camera_locked", False)),
        camera_lock_reason=sess.get("camera_lock_reason"),
        audio_warning_count=int(sess.get("audio_warning_count", 0)),
        questions=ordered_questions,
        answers=answers_map,
    )


async def save_exam_answer(session_id: str, user: Dict[str, Any], req: SaveAnswerRequest) -> SaveAnswerResponse:
    db = get_database()
    sess_oid = oid(session_id, "session_id")
    sess = await db["examination_sessions"].find_one({"_id": sess_oid})
    if not sess:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Examination session not found")
    if sess["user_id"] != str(user["_id"]):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot modify another user's session")
    if sess["status"] != "in_progress":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Session is already {sess['status']}")
    if sess.get("camera_locked"):
        raise HTTPException(
            status_code=status.HTTP_423_LOCKED,
            detail=sess.get("camera_lock_reason")
            or "Examination paused: live camera face verification is required before saving answers.",
        )

    now = datetime.now(timezone.utc)
    exp = sess["expires_at"]
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if now >= exp:
        await finalize_exam_session(session_id, user, SubmitExamRequest(auto_submitted=True, reason="timer_expired"))
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Examination timer expired; session auto-submitted")

    if req.question_id not in sess["question_ids"]:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Question does not belong to this examination session")

    await db["examination_answers"].update_one(
        {"session_id": session_id, "question_id": req.question_id},
        {
            "$set": {
                "session_id": session_id,
                "user_id": str(user["_id"]),
                "question_id": req.question_id,
                "selected_answer": req.selected_answer,
                "marked_for_review": req.marked_for_review,
                "saved_at": now,
            },
            "$inc": {"time_spent_sec": req.time_spent_sec},
        },
        upsert=True,
    )

    adaptive_next: Optional[QuestionPublicForExam] = None
    current_diff = sess.get("current_difficulty", "medium")
    q_count_now = len(sess["question_ids"])

    # Adaptive routing: unlock next question atomically when user answers the current frontier question
    if (
        sess["exam_mode"] == "adaptive"
        and req.selected_answer is not None
        and req.question_id == sess["question_ids"][-1]
        and q_count_now < sess["total_target_questions"]
    ):
        q_doc = await db["questions"].find_one({"_id": ObjectId(req.question_id)})
        if q_doc:
            is_correct, is_unanswered = _evaluate_answer(q_doc, req.selected_answer)
            if not is_unanswered:
                idx = DIFFICULTY_ORDER.index(current_diff) if current_diff in DIFFICULTY_ORDER else 1
                next_idx = min(2, idx + 1) if is_correct else max(0, idx - 1)
                current_diff = DIFFICULTY_ORDER[next_idx]

        pools = sess.get("adaptive_pools", {})
        next_qid: Optional[str] = None
        probe_order = [current_diff, "medium", "easy", "hard"]
        for lvl in probe_order:
            bucket = pools.get(lvl, [])
            while bucket:
                cand = bucket.pop(0)
                if cand not in sess["question_ids"]:
                    next_qid = cand
                    current_diff = lvl
                    break
            if next_qid:
                break

        if next_qid:
            next_q_doc = await db["questions"].find_one({"_id": ObjectId(next_qid)})
            if next_q_doc:
                frontier_check = f"question_ids.{q_count_now - 1}"
                advanced = await db["examination_sessions"].find_one_and_update(
                    {
                        "_id": sess_oid,
                        "status": "in_progress",
                        frontier_check: req.question_id,
                        "question_ids": {"$size": q_count_now},
                    },
                    {
                        "$push": {"question_ids": next_qid},
                        "$set": {"adaptive_pools": pools, "current_difficulty": current_diff},
                    },
                )
                if advanced:
                    adaptive_next = _build_public_question(next_q_doc, sess.get("option_orders", {}).get(next_qid))

    return SaveAnswerResponse(
        saved=True,
        saved_at=now,
        remaining_seconds=max(0, int((exp - now).total_seconds())),
        adaptive_next_question=adaptive_next,
        current_difficulty=current_diff,
    )


async def finalize_exam_session(
    session_id: str,
    user: Dict[str, Any],
    req: SubmitExamRequest,
) -> ExamResultResponse:
    db = get_database()
    sess_oid = oid(session_id, "session_id")
    now = datetime.now(timezone.utc)

    # Atomic status transition prevents duplicate submissions under race conditions
    existing = await db["examination_sessions"].find_one({"_id": sess_oid})
    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Examination session not found")
    if existing["user_id"] != str(user["_id"]) and user.get("role") != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

    if existing["status"] in {"submitted", "expired"}:
        res_doc = await db["examination_results"].find_one({"session_id": session_id})
        if res_doc:
            return _result_doc_to_response(res_doc, existing.get("show_explanations_on_submit", True))
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Examination has already been submitted")

    final_status = "expired" if req.auto_submitted and req.reason == "timer_expired" else "submitted"
    locked_sess = await db["examination_sessions"].find_one_and_update(
        {"_id": sess_oid, "status": {"$in": ["in_progress", "paused"]}},
        {"$set": {"status": final_status, "submitted_at": now, "submit_reason": req.reason}},
    )
    if not locked_sess:
        res_doc = await db["examination_results"].find_one({"session_id": session_id})
        if res_doc:
            return _result_doc_to_response(res_doc, existing.get("show_explanations_on_submit", True))
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Examination already submitted")

    q_oids = [ObjectId(qid) for qid in locked_sess["question_ids"]]
    q_docs = await db["questions"].find({"_id": {"$in": q_oids}}).to_list(length=len(q_oids))
    q_by_id = {str(q["_id"]): q for q in q_docs}

    ans_docs = await db["examination_answers"].find({"session_id": session_id}).to_list(length=500)
    ans_by_qid = {a["question_id"]: a for a in ans_docs}

    correct_count = 0
    incorrect_count = 0
    unanswered_count = 0
    raw_score = 0.0
    max_score = 0.0

    cat_stats: Dict[str, Dict[str, int]] = {}
    diff_stats: Dict[str, Dict[str, int]] = {}
    breakdown: List[Dict[str, Any]] = []

    for qid in locked_sess["question_ids"]:
        q = q_by_id.get(qid)
        if not q:
            continue
        ans = ans_by_qid.get(qid, {})
        u_ans = ans.get("selected_answer")
        time_spent = int(ans.get("time_spent_sec", 0))
        is_correct, is_unanswered = _evaluate_answer(q, u_ans)
        weight = DIFFICULTY_WEIGHTS.get(q["difficulty"], 1.0)
        max_score += weight

        if is_unanswered:
            unanswered_count += 1
        elif is_correct:
            correct_count += 1
            raw_score += weight
        else:
            incorrect_count += 1

        sub = q["subcategory"]
        cat_stats.setdefault(sub, {"total": 0, "correct": 0})
        cat_stats[sub]["total"] += 1
        if is_correct:
            cat_stats[sub]["correct"] += 1

        diff = q["difficulty"]
        diff_stats.setdefault(diff, {"total": 0, "correct": 0})
        diff_stats[diff]["total"] += 1
        if is_correct:
            diff_stats[diff]["correct"] += 1

        breakdown.append(
            {
                "question_id": qid,
                "statement": q["statement"],
                "subcategory": sub,
                "difficulty": diff,
                "question_type": q["question_type"],
                "user_answer": u_ans,
                "correct_answer": q["correct_answer"],
                "is_correct": is_correct,
                "is_unanswered": is_unanswered,
                "explanation": q["explanation"],
                "time_spent_sec": time_spent,
            }
        )

    total_q = len(breakdown)
    accuracy_pct = round((correct_count / total_q * 100.0), 2) if total_q else 0.0
    weighted_pct = round((raw_score / max_score * 100.0), 2) if max_score else 0.0

    started_at = locked_sess["started_at"]
    if started_at.tzinfo is None:
        started_at = started_at.replace(tzinfo=timezone.utc)
    time_taken_sec = max(1, int((now - started_at).total_seconds()))
    avg_time = round(time_taken_sec / total_q, 2) if total_q else 0.0

    cat_metrics = [
        CategoryMetric(
            name=name,
            total=st["total"],
            correct=st["correct"],
            accuracy_pct=round(st["correct"] / st["total"] * 100.0, 1) if st["total"] else 0.0,
        )
        for name, st in cat_stats.items()
    ]
    diff_metrics = [
        CategoryMetric(
            name=name.title(),
            total=st["total"],
            correct=st["correct"],
            accuracy_pct=round(st["correct"] / st["total"] * 100.0, 1) if st["total"] else 0.0,
        )
        for name, st in diff_stats.items()
    ]

    strengths = [m.name for m in cat_metrics if m.accuracy_pct >= 70.0]
    weaknesses = [m.name for m in cat_metrics if m.accuracy_pct < 55.0]
    suggestions: List[str] = []
    if weaknesses:
        suggestions.append(f"Prioritize targeted practice in: {', '.join(weaknesses)}.")
    if unanswered_count > 0:
        suggestions.append(f"You left {unanswered_count} question(s) unanswered; practice pacing under timed conditions.")
    if accuracy_pct >= 80.0:
        suggestions.append("Strong command overall. Try Hard difficulty or Adaptive mode to stretch analytical depth.")
    elif not suggestions:
        suggestions.append("Consistent baseline performance. Review explanations on missed items to solidify core concepts.")

    # Integrate proctoring risk snapshot
    proctor_doc = await db["proctoring_sessions"].find_one({"exam_session_id": session_id})
    risk_score = int(proctor_doc.get("risk_score", 0)) if proctor_doc else 0
    risk_level = proctor_doc.get("risk_level", "normal") if proctor_doc else "normal"
    malpractice_reasons = {
        "tab_switch_violation",
        "camera_malpractice_limit_exceeded",
        "background_audio_violation",
        "fullscreen_limit_exceeded",
        "high_risk_threshold_exceeded",
    }
    review_status = "flagged" if (risk_score >= 70 or req.reason in malpractice_reasons) else "approved"

    if proctor_doc:
        await db["proctoring_sessions"].update_one(
            {"_id": proctor_doc["_id"]},
            {"$set": {"status": "completed", "updated_at": now}},
        )

    result_doc = {
        "session_id": session_id,
        "user_id": locked_sess["user_id"],
        "assessment_id": locked_sess.get("assessment_id"),
        "assessment_title": locked_sess["assessment_title"],
        "category": locked_sess["category"],
        "exam_mode": locked_sess["exam_mode"],
        "total_questions": total_q,
        "correct_count": correct_count,
        "incorrect_count": incorrect_count,
        "unanswered_count": unanswered_count,
        "raw_score": round(raw_score, 2),
        "max_score": round(max_score, 2),
        "weighted_score_pct": weighted_pct,
        "accuracy_pct": accuracy_pct,
        "time_taken_sec": time_taken_sec,
        "avg_time_per_question_sec": avg_time,
        "category_breakdown": [m.model_dump() for m in cat_metrics],
        "difficulty_breakdown": [m.model_dump() for m in diff_metrics],
        "strengths": strengths,
        "weaknesses": weaknesses,
        "improvement_suggestions": suggestions,
        "review_status": review_status,
        "submit_reason": req.reason,
        "proctoring_risk_score": risk_score,
        "proctoring_risk_level": risk_level,
        "show_explanations": locked_sess.get("show_explanations_on_submit", True),
        "question_breakdown": breakdown,
        "submitted_at": now,
    }
    try:
        res = await db["examination_results"].insert_one(result_doc)
        result_doc["_id"] = res.inserted_id
    except Exception:
        await db["examination_sessions"].update_one(
            {"_id": sess_oid},
            {"$set": {"status": locked_sess["status"], "submitted_at": None, "submit_reason": None}},
        )
        raise

    await clear_exam_proctoring_cache(session_id)

    await create_notification(
        user_id=locked_sess["user_id"],
        title="Assessment Result Ready",
        message=f"{locked_sess['assessment_title']}: {accuracy_pct}% accuracy ({correct_count}/{total_q} correct).",
        category="result",
        link=f"/results/{session_id}",
    )
    return _result_doc_to_response(result_doc, locked_sess.get("show_explanations_on_submit", True))


def _result_doc_to_response(doc: Dict[str, Any], show_explanations: bool) -> ExamResultResponse:
    items = []
    for item in doc.get("question_breakdown", []):
        items.append(
            QuestionBreakdownItem(
                question_id=item["question_id"],
                statement=item["statement"],
                subcategory=item["subcategory"],
                difficulty=item["difficulty"],
                question_type=item["question_type"],
                user_answer=item.get("user_answer"),
                correct_answer=item.get("correct_answer") if show_explanations else None,
                is_correct=item["is_correct"],
                is_unanswered=item["is_unanswered"],
                explanation=item.get("explanation") if show_explanations else None,
                time_spent_sec=item.get("time_spent_sec", 0),
            )
        )
    return ExamResultResponse(
        result_id=str(doc["_id"]),
        session_id=doc["session_id"],
        assessment_title=doc["assessment_title"],
        category=doc["category"],
        exam_mode=doc["exam_mode"],
        total_questions=doc["total_questions"],
        correct_count=doc["correct_count"],
        incorrect_count=doc["incorrect_count"],
        unanswered_count=doc["unanswered_count"],
        raw_score=doc["raw_score"],
        max_score=doc["max_score"],
        weighted_score_pct=doc["weighted_score_pct"],
        accuracy_pct=doc["accuracy_pct"],
        time_taken_sec=doc["time_taken_sec"],
        avg_time_per_question_sec=doc["avg_time_per_question_sec"],
        category_breakdown=[CategoryMetric(**m) for m in doc.get("category_breakdown", [])],
        difficulty_breakdown=[CategoryMetric(**m) for m in doc.get("difficulty_breakdown", [])],
        strengths=doc.get("strengths", []),
        weaknesses=doc.get("weaknesses", []),
        improvement_suggestions=doc.get("improvement_suggestions", []),
        review_status=doc.get("review_status", "approved"),
        submit_reason=doc.get("submit_reason"),
        proctoring_risk_score=doc.get("proctoring_risk_score", 0),
        proctoring_risk_level=doc.get("proctoring_risk_level", "normal"),
        show_explanations=show_explanations,
        question_breakdown=items,
        submitted_at=doc["submitted_at"],
    )


async def get_exam_result(session_id: str, user: Dict[str, Any]) -> ExamResultResponse:
    db = get_database()
    doc = await db["examination_results"].find_one({"session_id": session_id})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Examination result not found")
    if doc["user_id"] != str(user["_id"]) and user.get("role") != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
    return _result_doc_to_response(doc, doc.get("show_explanations", True) or user.get("role") == "admin")
