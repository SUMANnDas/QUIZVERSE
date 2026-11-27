"""Proctoring service: risk scoring with dedup/decay, CV bridge, WebSocket hub, and policy enforcement."""

import asyncio
from datetime import datetime, timedelta, timezone
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Set
from fastapi import HTTPException, WebSocket, status
import httpx

from app.core.config import get_settings
from app.core.database import get_database
from app.core.logging import get_logger
from app.repositories.base import oid, serialize_doc
from app.schemas.proctoring import (
    BrowserEventRequest,
    CameraCheckResponse,
    FrameAnalyzeRequest,
    ProctoringConsentRequest,
    ProctoringReviewDecisionRequest,
)
from app.services.audit_service import create_notification, record_audit_log

logger = get_logger("quizverse.proctoring")

# Ensure workspace root is importable for embedded computer_vision package
_ROOT_DIR = str(Path(__file__).resolve().parents[3])
if _ROOT_DIR not in sys.path:
    sys.path.insert(0, _ROOT_DIR)

from computer_vision.models.schemas import CVConfig, FrameAnalysisResult  # noqa: E402
from computer_vision.proctoring.pipeline import ProctoringFramePipeline  # noqa: E402

DEFAULT_RISK_WEIGHTS: Dict[str, int] = {
    "tab_switch": 10,
    "window_blur": 5,
    "browser_minimized": 8,
    "fullscreen_exit": 10,
    "copy_attempt": 8,
    "paste_attempt": 12,
    "right_click": 4,
    "print_attempt": 15,
    "restricted_shortcut": 10,
    "suspicious_navigation": 15,
    "network_interruption": 3,
    "camera_permission_revoked": 20,
    "face_absent_prolonged": 15,
    "face_disappeared": 4,
    "face_reappeared": 0,
    "multiple_faces": 30,
    "device_detected": 35,
    "camera_interruption": 15,
    "gaze_away_prolonged": 6,
    "head_pose_away_prolonged": 6,
}

SEVERITY_BY_EVENT: Dict[str, str] = {
    "window_blur": "low",
    "network_interruption": "low",
    "face_disappeared": "low",
    "face_reappeared": "low",
    "gaze_away_prolonged": "low",
    "head_pose_away_prolonged": "low",
    "right_click": "low",
    "tab_switch": "medium",
    "browser_minimized": "medium",
    "fullscreen_exit": "medium",
    "copy_attempt": "medium",
    "paste_attempt": "medium",
    "restricted_shortcut": "medium",
    "camera_interruption": "medium",
    "print_attempt": "high",
    "suspicious_navigation": "high",
    "camera_permission_revoked": "high",
    "face_absent_prolonged": "high",
    "multiple_faces": "high",
    "device_detected": "high",
}


def classify_risk_level(score: int) -> str:
    if score >= 70:
        return "high"
    if score >= 40:
        return "moderate"
    if score >= 20:
        return "low"
    return "normal"


class ProctoringWSManager:
    """Manages real-time WebSocket subscribers for admin live proctoring and exam sessions."""

    def __init__(self) -> None:
        self._admin_clients: Set[WebSocket] = set()
        self._session_clients: Dict[str, Set[WebSocket]] = {}
        self._lock = asyncio.Lock()

    async def connect_admin(self, ws: WebSocket) -> None:
        await ws.accept()
        async with self._lock:
            self._admin_clients.add(ws)

    async def disconnect_admin(self, ws: WebSocket) -> None:
        async with self._lock:
            self._admin_clients.discard(ws)

    async def connect_session(self, session_id: str, ws: WebSocket) -> None:
        await ws.accept()
        async with self._lock:
            self._session_clients.setdefault(session_id, set()).add(ws)

    async def disconnect_session(self, session_id: str, ws: WebSocket) -> None:
        async with self._lock:
            if session_id in self._session_clients:
                self._session_clients[session_id].discard(ws)

    async def broadcast_event(self, exam_session_id: str, payload: Dict[str, Any]) -> None:
        async with self._lock:
            admins = list(self._admin_clients)
            sess_ws = list(self._session_clients.get(exam_session_id, set()))

        for ws in admins:
            try:
                await ws.send_json(payload)
            except Exception:
                await self.disconnect_admin(ws)
        for ws in sess_ws:
            try:
                await ws.send_json(payload)
            except Exception:
                await self.disconnect_session(exam_session_id, ws)


ws_manager = ProctoringWSManager()

_embedded_pipeline: Optional[ProctoringFramePipeline] = None


def get_cv_pipeline() -> ProctoringFramePipeline:
    global _embedded_pipeline
    if _embedded_pipeline is None:
        settings = get_settings()
        _embedded_pipeline = ProctoringFramePipeline(
            config=CVConfig(
                yolo_enabled=settings.YOLO_ENABLED,
                yolo_model_path=settings.YOLO_MODEL_PATH,
                yolo_confidence_threshold=settings.YOLO_CONFIDENCE_THRESHOLD,
            )
        )
    return _embedded_pipeline


async def _run_cv_analysis(session_id: str, frame_base64: str, track_temporal: bool = True) -> FrameAnalysisResult:
    settings = get_settings()
    if settings.CV_SERVICE_MODE == "service":
        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.post(
                    f"{settings.CV_SERVICE_URL}/analyze-frame",
                    headers={"X-CV-Key": settings.CV_SERVICE_API_KEY},
                    json={
                        "session_id": session_id,
                        "frame_base64": frame_base64,
                        "consent_granted": True,
                        "track_temporal": track_temporal,
                    },
                )
                resp.raise_for_status()
                return FrameAnalysisResult(**resp.json())
        except Exception as exc:
            logger.warning("External CV service unavailable; falling back to embedded CV pipeline", extra={"extra_data": {"error": str(exc)}})

    pipeline = get_cv_pipeline()
    return await asyncio.to_thread(pipeline.analyze_base64_frame, session_id, frame_base64, track_temporal)


async def run_camera_check(frame_base64: str) -> CameraCheckResponse:
    """Pre-exam camera & face verification (ephemeral, no session mutation)."""
    res = await _run_cv_analysis("precheck", frame_base64, track_temporal=False)
    if not res.camera_ok or res.obstruction_detected:
        msg = "Camera obstructed or lighting is too dim. Please uncover your lens and improve lighting."
    elif res.faces_detected == 0:
        msg = "No face detected. Please center yourself in front of the webcam."
    elif res.faces_detected > 1:
        msg = "Multiple faces detected. Ensure you are alone in the camera frame."
    else:
        msg = "Camera and single-face visibility verified."

    return CameraCheckResponse(
        camera_ok=res.camera_ok and res.faces_detected == 1,
        faces_detected=res.faces_detected,
        lighting_ok=res.lighting_ok,
        obstruction_detected=res.obstruction_detected,
        head_pose=res.head_pose,
        message=msg,
    )


async def ensure_proctoring_session(
    exam_session_id: str,
    user_id: str,
    camera_connected: bool,
    consent_granted: bool,
    assessment_title: str,
) -> str:
    db = get_database()
    existing = await db["proctoring_sessions"].find_one({"exam_session_id": exam_session_id})
    if existing:
        return str(existing["_id"])

    now = datetime.now(timezone.utc)
    doc = {
        "exam_session_id": exam_session_id,
        "user_id": user_id,
        "assessment_title": assessment_title,
        "status": "active",
        "consent_granted": consent_granted,
        "snapshot_consent_granted": False,
        "camera_connected": camera_connected,
        "face_status": "one_face" if camera_connected else "not_started",
        "faces_detected": 1 if camera_connected else 0,
        "head_pose": "facing_screen" if camera_connected else "unknown",
        "gaze_status": "center" if camera_connected else "unknown",
        "device_alerts": 0,
        "browser_violations": 0,
        "tab_switch_count": 0,
        "fullscreen_exit_count": 0,
        "camera_warning_count": 0,
        "event_counts": {},
        "risk_score": 0,
        "risk_level": "normal",
        "review_status": "pending",
        "admin_notes": None,
        "last_decay_at": now,
        "created_at": now,
        "updated_at": now,
    }
    res = await db["proctoring_sessions"].insert_one(doc)
    return str(res.inserted_id)


async def record_consent(user: Dict[str, Any], req: ProctoringConsentRequest) -> Dict[str, Any]:
    db = get_database()
    exam_sess = await db["examination_sessions"].find_one({"_id": oid(req.exam_session_id, "exam_session_id")})
    if not exam_sess or exam_sess["user_id"] != str(user["_id"]):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Examination session not found")

    now = datetime.now(timezone.utc)
    await db["proctoring_sessions"].update_one(
        {"exam_session_id": req.exam_session_id},
        {
            "$set": {
                "camera_connected": req.camera_permission_granted,
                "consent_granted": req.monitoring_consent_accepted,
                "snapshot_consent_granted": req.snapshot_consent_accepted,
                "updated_at": now,
            }
        },
    )
    return {"recorded": True}


async def _get_risk_settings() -> Dict[str, Any]:
    db = get_database()
    doc = await db["system_settings"].find_one({"key": "global"}) or {}
    weights = {**DEFAULT_RISK_WEIGHTS, **doc.get("risk_weights", {})}
    return {
        "weights": weights,
        "dedup_window_sec": int(doc.get("event_dedup_window_seconds", 6)),
        "decay_per_min": int(doc.get("risk_decay_per_minute", 1)),
        "auto_pause_threshold": int(doc.get("auto_pause_threshold", 75)),
        "auto_submit_threshold": int(doc.get("auto_submit_threshold", 90)),
    }


CAMERA_MALPRACTICE_MESSAGES: Dict[str, str] = {
    "multiple_faces": "Multiple faces detected in camera view. Ensure you are alone.",
    "device_detected": "Unauthorized electronic device detected in camera view.",
    "face_absent_prolonged": "Candidate face missing from camera view for an extended period.",
    "camera_interruption": "Camera stream interrupted, covered, or frozen.",
    "camera_permission_revoked": "Webcam permission was revoked or camera disconnected.",
    "head_pose_away_prolonged": "Repeated head orientation away from the screen detected.",
    "gaze_away_prolonged": "Sustained eye gaze away from the examination screen detected.",
}


async def _append_proctoring_event(
    proctor_doc: Dict[str, Any],
    exam_sess: Dict[str, Any],
    event_type: str,
    source: str,
    details: Dict[str, Any],
    bypass_dedup: bool = False,
) -> Optional[Dict[str, Any]]:
    db = get_database()
    cfg = await _get_risk_settings()
    now = datetime.now(timezone.utc)
    proctor_id = str(proctor_doc["_id"])

    # Event deduplication within cooldown window (bypassed for immediate termination events)
    if not bypass_dedup:
        recent = await db["proctoring_events"].find_one(
            {
                "proctoring_session_id": proctor_id,
                "event_type": event_type,
                "timestamp": {"$gte": now - timedelta(seconds=cfg["dedup_window_sec"])},
            }
        )
        if recent:
            return None

    # Time-based decay since last update
    last_decay = proctor_doc.get("last_decay_at") or proctor_doc.get("updated_at") or now
    if last_decay.tzinfo is None:
        last_decay = last_decay.replace(tzinfo=timezone.utc)
    elapsed_mins = max(0.0, (now - last_decay).total_seconds() / 60.0)
    decay_pts = int(elapsed_mins * cfg["decay_per_min"])

    base_pts = int(cfg["weights"].get(event_type, 8))
    prior_count = int(proctor_doc.get("event_counts", {}).get(event_type, 0))
    # Weighted repeat multiplier (+25% per prior incident, capped at 2.0x)
    multiplier = min(2.0, 1.0 + 0.25 * prior_count)
    added_pts = int(round(base_pts * multiplier))

    current_score = max(0, int(proctor_doc.get("risk_score", 0)) - decay_pts)
    new_score = min(100, current_score + added_pts)
    new_level = classify_risk_level(new_score)
    severity = SEVERITY_BY_EVENT.get(event_type, "medium")

    event_doc = {
        "proctoring_session_id": proctor_id,
        "exam_session_id": str(exam_sess["_id"]),
        "user_id": proctor_doc["user_id"],
        "event_type": event_type,
        "source": source,
        "severity": severity,
        "risk_points": added_pts,
        "details": details,
        "timestamp": now,
        "ttl_expires_at": now + timedelta(days=90),
    }
    res = await db["proctoring_events"].insert_one(event_doc)
    event_doc["_id"] = res.inserted_id

    inc_fields: Dict[str, int] = {f"event_counts.{event_type}": 1}
    if source == "browser":
        inc_fields["browser_violations"] = 1
    if event_type == "tab_switch":
        inc_fields["tab_switch_count"] = 1
    if event_type == "fullscreen_exit":
        inc_fields["fullscreen_exit_count"] = 1
    if event_type == "device_detected":
        inc_fields["device_alerts"] = 1
    if event_type in CAMERA_MALPRACTICE_MESSAGES:
        inc_fields["camera_warning_count"] = 1

    await db["proctoring_sessions"].update_one(
        {"_id": proctor_doc["_id"]},
        {
            "$set": {
                "risk_score": new_score,
                "risk_level": new_level,
                "last_decay_at": now,
                "updated_at": now,
            },
            "$inc": inc_fields,
        },
    )

    serialized_event = serialize_doc(event_doc)
    await ws_manager.broadcast_event(
        str(exam_sess["_id"]),
        {
            "type": "proctoring_event",
            "exam_session_id": str(exam_sess["_id"]),
            "risk_score": new_score,
            "risk_level": new_level,
            "event": serialized_event,
        },
    )
    return {
        "event": serialized_event,
        "risk_score": new_score,
        "risk_level": new_level,
    }


def _evaluate_policy_action(proctor_doc: Dict[str, Any], exam_sess: Dict[str, Any], new_score: int, event_type: str) -> str:
    policy = exam_sess.get("proctoring_policy", {})
    if event_type in {"tab_switch", "browser_minimized"} and policy.get("auto_submit_on_tab_switch", True):
        return "auto_submit"
    if policy.get("auto_submit_on_high_risk") and new_score >= int(policy.get("high_risk_threshold", 85)):
        return "auto_submit"
    if event_type in CAMERA_MALPRACTICE_MESSAGES:
        max_warnings = int(policy.get("max_camera_warnings", 3))
        warnings_now = int(proctor_doc.get("camera_warning_count", 0)) + 1
        return "auto_submit" if warnings_now >= max_warnings else "warning"
    if new_score >= 70:
        return "admin_review_flagged"
    if new_score >= 40:
        return "warning"
    return "logged"


async def _trigger_auto_submit(exam_session_id: str, user: Dict[str, Any], reason: str) -> None:
    from app.schemas.assessment import SubmitExamRequest
    from app.services.exam_service import finalize_exam_session

    await finalize_exam_session(
        exam_session_id,
        user,
        SubmitExamRequest(auto_submitted=True, reason=reason),
    )


async def process_browser_event(user: Dict[str, Any], req: BrowserEventRequest) -> Dict[str, Any]:
    db = get_database()
    exam_sess = await db["examination_sessions"].find_one({"_id": oid(req.exam_session_id, "exam_session_id")})
    if not exam_sess or exam_sess["user_id"] != str(user["_id"]):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Examination session not found")
    if exam_sess["status"] != "in_progress":
        return {"logged": False, "reason": "session_not_active"}

    proctor_id = await ensure_proctoring_session(
        exam_session_id=req.exam_session_id,
        user_id=str(user["_id"]),
        camera_connected=exam_sess.get("webcam_enabled", False),
        consent_granted=exam_sess.get("proctoring_consent", False),
        assessment_title=exam_sess.get("assessment_title", "Assessment"),
    )
    proctor_doc = await db["proctoring_sessions"].find_one({"_id": oid(proctor_id)})
    policy = exam_sess.get("proctoring_policy", {})
    is_tab_termination = req.event_type in {"tab_switch", "browser_minimized"} and policy.get("auto_submit_on_tab_switch", True)

    outcome = await _append_proctoring_event(
        proctor_doc,
        exam_sess,
        req.event_type,
        "browser",
        req.details,
        bypass_dedup=is_tab_termination,
    )
    if not outcome:
        return {"logged": False, "deduplicated": True, "risk_score": proctor_doc["risk_score"], "risk_level": proctor_doc["risk_level"]}

    action = _evaluate_policy_action(proctor_doc, exam_sess, outcome["risk_score"], req.event_type)
    auto_submitted = False
    warning_msg: Optional[str] = None
    max_cam_warnings = int(policy.get("max_camera_warnings", 3))
    cam_warnings = int(proctor_doc.get("camera_warning_count", 0)) + (1 if req.event_type in CAMERA_MALPRACTICE_MESSAGES else 0)

    if action == "auto_submit":
        reason = (
            "tab_switch_violation"
            if req.event_type in {"tab_switch", "browser_minimized"}
            else "camera_malpractice_limit_exceeded"
            if req.event_type in CAMERA_MALPRACTICE_MESSAGES
            else "high_risk_threshold_exceeded"
        )
        await _trigger_auto_submit(req.exam_session_id, user, reason)
        auto_submitted = True
        warning_msg = (
            "Tab switching detected. Examination ended and auto-submitted."
            if reason == "tab_switch_violation"
            else f"Camera malpractice warning {cam_warnings}/{max_cam_warnings} reached. Examination cancelled and auto-submitted."
        )
    elif req.event_type in CAMERA_MALPRACTICE_MESSAGES:
        warning_msg = f"Camera Warning ({cam_warnings}/{max_cam_warnings}): {CAMERA_MALPRACTICE_MESSAGES[req.event_type]}"

    return {
        "logged": True,
        "event": outcome["event"],
        "risk_score": outcome["risk_score"],
        "risk_level": outcome["risk_level"],
        "recommended_action": action,
        "auto_submitted": auto_submitted,
        "camera_warning_count": cam_warnings,
        "max_camera_warnings": max_cam_warnings,
        "warning_message": warning_msg,
    }


async def process_cv_frame(user: Dict[str, Any], req: FrameAnalyzeRequest) -> Dict[str, Any]:
    if not req.consent_granted:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Explicit camera monitoring consent is required")

    db = get_database()
    exam_sess = await db["examination_sessions"].find_one({"_id": oid(req.exam_session_id, "exam_session_id")})
    if not exam_sess or exam_sess["user_id"] != str(user["_id"]):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Examination session not found")
    if exam_sess["status"] != "in_progress":
        return {"processed": False, "reason": "session_not_active"}

    proctor_id = await ensure_proctoring_session(
        exam_session_id=req.exam_session_id,
        user_id=str(user["_id"]),
        camera_connected=True,
        consent_granted=True,
        assessment_title=exam_sess.get("assessment_title", "Assessment"),
    )
    proctor_doc = await db["proctoring_sessions"].find_one({"_id": oid(proctor_id)})
    if not proctor_doc.get("consent_granted"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Proctoring consent not recorded for session")

    cv_res = await _run_cv_analysis(req.exam_session_id, req.frame_base64, track_temporal=True)
    now = datetime.now(timezone.utc)
    await db["proctoring_sessions"].update_one(
        {"_id": proctor_doc["_id"]},
        {
            "$set": {
                "camera_connected": cv_res.camera_ok,
                "face_status": cv_res.face_status,
                "faces_detected": cv_res.faces_detected,
                "head_pose": cv_res.head_pose,
                "gaze_status": cv_res.gaze_status,
                "updated_at": now,
            }
        },
    )

    latest_risk = int(proctor_doc.get("risk_score", 0))
    latest_level = proctor_doc.get("risk_level", "normal")
    emitted_events = []
    policy = exam_sess.get("proctoring_policy", {})
    max_cam_warnings = int(policy.get("max_camera_warnings", 3))
    cam_warnings = int(proctor_doc.get("camera_warning_count", 0))
    recommended_action = "logged"
    warning_message: Optional[str] = None
    auto_submitted = False

    for ev in cv_res.events:
        proctor_doc = await db["proctoring_sessions"].find_one({"_id": proctor_doc["_id"]})
        outcome = await _append_proctoring_event(proctor_doc, exam_sess, ev.event_type, "computer_vision", ev.details)
        if outcome:
            latest_risk = outcome["risk_score"]
            latest_level = outcome["risk_level"]
            emitted_events.append(outcome["event"])
            if ev.event_type in CAMERA_MALPRACTICE_MESSAGES:
                cam_warnings = int(proctor_doc.get("camera_warning_count", 0)) + 1
                base_msg = CAMERA_MALPRACTICE_MESSAGES[ev.event_type]
                if cam_warnings >= max_cam_warnings:
                    recommended_action = "auto_submit"
                    warning_message = (
                        f"Camera Warning ({cam_warnings}/{max_cam_warnings}): {base_msg} "
                        "Maximum camera malpractice warnings exceeded. Examination cancelled and auto-submitted."
                    )
                    if not auto_submitted:
                        await _trigger_auto_submit(req.exam_session_id, user, "camera_malpractice_limit_exceeded")
                        auto_submitted = True
                else:
                    recommended_action = "warning"
                    warning_message = (
                        f"Camera Warning ({cam_warnings}/{max_cam_warnings}): {base_msg} "
                        f"Exam will be cancelled and auto-submitted at {max_cam_warnings} warnings."
                    )

    # Push live telemetry frame summary to connected admin dashboard
    await ws_manager.broadcast_event(
        req.exam_session_id,
        {
            "type": "cv_telemetry",
            "exam_session_id": req.exam_session_id,
            "camera_connected": cv_res.camera_ok,
            "face_status": cv_res.face_status,
            "faces_detected": cv_res.faces_detected,
            "head_pose": cv_res.head_pose,
            "gaze_status": cv_res.gaze_status,
            "camera_warning_count": cam_warnings,
            "max_camera_warnings": max_cam_warnings,
            "risk_score": latest_risk,
            "risk_level": latest_level,
        },
    )

    return {
        "processed": True,
        "analysis": cv_res.model_dump(),
        "risk_score": latest_risk,
        "risk_level": latest_level,
        "emitted_events": emitted_events,
        "camera_warning_count": cam_warnings,
        "max_camera_warnings": max_cam_warnings,
        "recommended_action": recommended_action,
        "warning_message": warning_message,
        "auto_submitted": auto_submitted,
    }


async def list_proctoring_sessions_admin(status_filter: Optional[str] = None) -> List[Dict[str, Any]]:
    db = get_database()
    query: Dict[str, Any] = {}
    if status_filter:
        query["status"] = status_filter
    sessions = await db["proctoring_sessions"].find(query).sort("updated_at", -1).limit(50).to_list(length=50)

    user_ids = list({s["user_id"] for s in sessions})
    users = await db["users"].find({"_id": {"$in": [oid(uid) for uid in user_ids if len(uid) == 24]}}).to_list(length=100)
    user_map = {str(u["_id"]): u for u in users}

    enriched: List[Dict[str, Any]] = []
    for s in sessions:
        sid = str(s["_id"])
        ev_docs = await db["proctoring_events"].find({"proctoring_session_id": sid}).sort("timestamp", -1).limit(10).to_list(length=10)
        u = user_map.get(s["user_id"], {})
        item = serialize_doc(s)
        item["user_email"] = u.get("email")
        item["user_name"] = u.get("full_name")
        item["latest_events"] = [serialize_doc(e) for e in ev_docs]
        enriched.append(item)
    return enriched


async def admin_review_proctoring_session(
    proctor_session_id: str,
    admin_user: Dict[str, Any],
    req: ProctoringReviewDecisionRequest,
) -> Dict[str, Any]:
    db = get_database()
    p_oid = oid(proctor_session_id, "proctoring_session_id")
    proctor_doc = await db["proctoring_sessions"].find_one({"_id": p_oid})
    if not proctor_doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Proctoring session not found")

    mapping = {"approve": "approved", "flag": "flagged", "invalidate": "invalidated"}
    new_review = mapping[req.action]
    now = datetime.now(timezone.utc)

    await db["proctoring_sessions"].update_one(
        {"_id": p_oid},
        {"$set": {"review_status": new_review, "admin_notes": req.admin_notes, "reviewed_by": str(admin_user["_id"]), "updated_at": now}},
    )
    await db["examination_results"].update_many(
        {"session_id": proctor_doc["exam_session_id"]},
        {"$set": {"review_status": new_review}},
    )
    if new_review == "invalidated":
        await db["examination_sessions"].update_one(
            {"_id": oid(proctor_doc["exam_session_id"])},
            {"$set": {"status": "invalidated"}},
        )

    await record_audit_log(
        actor_id=str(admin_user["_id"]),
        actor_email=admin_user["email"],
        action=f"proctoring_{req.action}",
        target_type="proctoring_session",
        target_id=proctor_session_id,
        details={"exam_session_id": proctor_doc["exam_session_id"], "notes": req.admin_notes},
    )
    await create_notification(
        user_id=proctor_doc["user_id"],
        title="Assessment Review Updated",
        message=f"Administrator review status set to '{new_review}' for your recent assessment.",
        category="proctoring",
        link=f"/results/{proctor_doc['exam_session_id']}",
    )
    updated = await db["proctoring_sessions"].find_one({"_id": p_oid})
    return serialize_doc(updated)
