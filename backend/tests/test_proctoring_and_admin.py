"""Proctoring risk scoring, browser event processing, and administrator governance tests."""

from types import SimpleNamespace
import base64
import cv2
import numpy as np
import pytest
from app.services import proctoring_service
from computer_vision.models.schemas import CVEvent, FrameAnalysisResult
from tests.test_auth_and_security import _register_and_verify


def _sample_jpg_b64() -> str:
    img = np.full((240, 320, 3), 130, dtype=np.uint8)
    ok, buf = cv2.imencode(".jpg", img)
    assert ok
    return "data:image/jpeg;base64," + base64.b64encode(buf.tobytes()).decode("ascii")


@pytest.mark.asyncio
async def test_tab_switch_immediately_ends_and_autosubmits_exam(client):
    user_toks = await _register_and_verify(client, "tabswitch@example.com")
    u_hdr = {"Authorization": f"Bearer {user_toks['access_token']}"}

    start = await client.post(
        "/api/v1/exams/start",
        headers=u_hdr,
        json={
            "category": "general_knowledge",
            "question_count": 5,
            "duration_minutes": 15,
            "proctoring_consent": True,
        },
    )
    assert start.status_code == 200
    exam_id = start.json()["session_id"]
    qid = start.json()["questions"][0]["question_id"]

    # First tab switch must immediately terminate & auto-submit the exam
    ev = await client.post(
        "/api/v1/proctoring/browser-event",
        headers=u_hdr,
        json={"exam_session_id": exam_id, "event_type": "tab_switch"},
    )
    assert ev.status_code == 200
    body = ev.json()
    assert body["auto_submitted"] is True
    assert body["recommended_action"] == "auto_submit"

    # Subsequent answer modifications must fail because exam is already submitted
    late_save = await client.put(
        f"/api/v1/exams/{exam_id}/answers",
        headers=u_hdr,
        json={"question_id": qid, "selected_answer": "a"},
    )
    assert late_save.status_code == 409

    # Result reflects termination reason and flagged review status
    res = await client.get(f"/api/v1/exams/{exam_id}/result", headers=u_hdr)
    assert res.status_code == 200
    assert res.json()["submit_reason"] == "tab_switch_violation"
    assert res.json()["review_status"] == "flagged"


@pytest.mark.asyncio
async def test_camera_malpractice_gives_warnings_then_cancels_after_three(client, monkeypatch):
    user_toks = await _register_and_verify(client, "camwarn@example.com")
    u_hdr = {"Authorization": f"Bearer {user_toks['access_token']}"}

    start = await client.post(
        "/api/v1/exams/start",
        headers=u_hdr,
        json={
            "category": "general_knowledge",
            "question_count": 5,
            "duration_minutes": 15,
            "proctoring_consent": True,
            "webcam_enabled": True,
        },
    )
    assert start.status_code == 200
    exam_id = start.json()["session_id"]

    # Simulate 3 distinct camera malpractice events across frames
    malpractice_sequence = [
        CVEvent(event_type="multiple_faces", severity="high", details={"faces_detected": 2}),
        CVEvent(event_type="device_detected", severity="high", details={"devices": [{"label": "cell_phone", "confidence": 0.9}]}),
        CVEvent(event_type="camera_interruption", severity="medium", details={"obstruction_detected": True}),
    ]
    call_idx = {"i": 0}

    async def fake_cv_analysis(session_id: str, frame_base64: str, track_temporal: bool = True):
        ev = malpractice_sequence[call_idx["i"]]
        call_idx["i"] += 1
        return FrameAnalysisResult(
            camera_ok=ev.event_type != "camera_interruption",
            faces_detected=2 if ev.event_type == "multiple_faces" else 1,
            face_status="multiple_faces" if ev.event_type == "multiple_faces" else "one_face",
            head_pose="facing_screen",
            gaze_status="center",
            events=[ev],
        )

    monkeypatch.setattr(proctoring_service, "_run_cv_analysis", fake_cv_analysis)

    # Warning 1 of 3
    w1 = await client.post(
        "/api/v1/proctoring/frame",
        headers=u_hdr,
        json={"exam_session_id": exam_id, "frame_base64": _sample_jpg_b64(), "consent_granted": True},
    )
    assert w1.status_code == 200
    assert w1.json()["recommended_action"] == "warning"
    assert w1.json()["camera_warning_count"] == 1
    assert w1.json()["auto_submitted"] is False
    assert "Warning (1/3)" in w1.json()["warning_message"]

    # Warning 2 of 3
    w2 = await client.post(
        "/api/v1/proctoring/frame",
        headers=u_hdr,
        json={"exam_session_id": exam_id, "frame_base64": _sample_jpg_b64(), "consent_granted": True},
    )
    assert w2.status_code == 200
    assert w2.json()["recommended_action"] == "warning"
    assert w2.json()["camera_warning_count"] == 2
    assert w2.json()["auto_submitted"] is False
    assert "Warning (2/3)" in w2.json()["warning_message"]

    # Warning 3 of 3 -> exam cancelled & auto-submitted
    w3 = await client.post(
        "/api/v1/proctoring/frame",
        headers=u_hdr,
        json={"exam_session_id": exam_id, "frame_base64": _sample_jpg_b64(), "consent_granted": True},
    )
    assert w3.status_code == 200
    assert w3.json()["recommended_action"] == "auto_submit"
    assert w3.json()["camera_warning_count"] == 3
    assert w3.json()["auto_submitted"] is True

    res = await client.get(f"/api/v1/exams/{exam_id}/result", headers=u_hdr)
    assert res.status_code == 200
    assert res.json()["submit_reason"] == "camera_malpractice_limit_exceeded"
    assert res.json()["review_status"] == "flagged"


@pytest.mark.asyncio
async def test_proctoring_events_risk_scoring_and_admin_review(client):
    user_toks = await _register_and_verify(client, "proctored@example.com")
    u_hdr = {"Authorization": f"Bearer {user_toks['access_token']}"}

    admin_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "admin@example.com", "password": "AdminPass!2026"},
    )
    assert admin_login.status_code == 200
    a_hdr = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}

    # Start exam with proctoring consent
    start = await client.post(
        "/api/v1/exams/start",
        headers=u_hdr,
        json={
            "category": "general_knowledge",
            "question_count": 5,
            "duration_minutes": 15,
            "proctoring_consent": True,
            "webcam_enabled": True,
        },
    )
    assert start.status_code == 200
    exam_id = start.json()["session_id"]

    # Report non-terminating browser violation events (fullscreen_exit & copy_attempt)
    ev1 = await client.post(
        "/api/v1/proctoring/browser-event",
        headers=u_hdr,
        json={"exam_session_id": exam_id, "event_type": "fullscreen_exit", "details": {"count": 1}},
    )
    assert ev1.status_code == 200
    assert ev1.json()["logged"] is True
    assert ev1.json()["risk_score"] == 10

    # Immediate duplicate fullscreen_exit within dedup window is deduplicated
    ev_dup = await client.post(
        "/api/v1/proctoring/browser-event",
        headers=u_hdr,
        json={"exam_session_id": exam_id, "event_type": "fullscreen_exit"},
    )
    assert ev_dup.status_code == 200
    assert ev_dup.json().get("deduplicated") is True

    # Different violation type adds points
    ev2 = await client.post(
        "/api/v1/proctoring/browser-event",
        headers=u_hdr,
        json={"exam_session_id": exam_id, "event_type": "copy_attempt"},
    )
    assert ev2.status_code == 200
    assert ev2.json()["risk_score"] == 18
    assert ev2.json()["risk_level"] == "normal"

    # CV frame consent check
    frame_denied = await client.post(
        "/api/v1/proctoring/frame",
        headers=u_hdr,
        json={"exam_session_id": exam_id, "frame_base64": _sample_jpg_b64(), "consent_granted": False},
    )
    assert frame_denied.status_code == 403

    # Admin inspects proctoring sessions & submits review decision
    sessions_res = await client.get("/api/v1/admin/proctoring/sessions", headers=a_hdr)
    assert sessions_res.status_code == 200
    sessions = sessions_res.json()
    assert len(sessions) >= 1
    proctor_id = sessions[0]["id"]

    review = await client.post(
        f"/api/v1/admin/proctoring/sessions/{proctor_id}/review",
        headers=a_hdr,
        json={"action": "flag", "admin_notes": "Candidate switched tabs and exited fullscreen."},
    )
    assert review.status_code == 200
    assert review.json()["review_status"] == "flagged"

    # Audit log contains the admin review action
    audits = await client.get("/api/v1/admin/audit-logs", headers=a_hdr)
    assert audits.status_code == 200
    assert any(a["action"] == "proctoring_flag" for a in audits.json()["items"])


@pytest.mark.asyncio
async def test_admin_question_crud_duplicate_guard_and_csv_import(client):
    admin_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "admin@example.com", "password": "AdminPass!2026"},
    )
    a_hdr = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}

    q_payload = {
        "statement": "Which protocol resolves IP addresses to MAC addresses on a LAN?",
        "category": "general_knowledge",
        "subcategory": "Computer Science",
        "difficulty": "medium",
        "question_type": "single_choice",
        "options": [{"id": "a", "text": "DNS"}, {"id": "b", "text": "ARP"}, {"id": "c", "text": "BGP"}],
        "correct_answer": "b",
        "explanation": "ARP (Address Resolution Protocol) maps IPv4 addresses to MAC hardware addresses.",
        "validation_status": "verified",
    }
    created = await client.post("/api/v1/admin/questions", headers=a_hdr, json=q_payload)
    assert created.status_code == 201

    # Duplicate content hash must return 409 Conflict
    dup = await client.post("/api/v1/admin/questions", headers=a_hdr, json=q_payload)
    assert dup.status_code == 409

    # Bulk JSON import handles new + duplicate gracefully
    imp = await client.post(
        "/api/v1/admin/questions/import",
        headers=a_hdr,
        json=[
            q_payload,
            {
                "statement": "What is the square root of 225?",
                "category": "iq_reasoning",
                "subcategory": "Mathematical Aptitude",
                "difficulty": "easy",
                "question_type": "numerical",
                "options": [],
                "correct_answer": 15,
                "explanation": "15 * 15 = 225.",
                "validation_status": "verified",
            },
        ],
    )
    assert imp.status_code == 200
    assert imp.json()["imported_count"] == 1
    assert imp.json()["duplicate_count"] == 1

    # Multipart CSV file upload
    csv_data = (
        "statement,category,subcategory,difficulty,question_type,option_a,option_b,option_c,option_d,correct_answer,explanation,validation_status\n"
        '"Which gas makes up roughly 78% of Earth atmosphere?",general_knowledge,Science,easy,single_choice,Oxygen,Nitrogen,Argon,CO2,b,"Nitrogen is ~78% of dry air.",verified\n'
    )
    csv_res = await client.post(
        "/api/v1/admin/questions/import",
        headers=a_hdr,
        files={"file": ("sample.csv", csv_data.encode("utf-8"), "text/csv")},
    )
    assert csv_res.status_code == 200
    assert csv_res.json()["imported_count"] == 1

    # Admin user list + suspend/activate
    users_res = await client.get("/api/v1/admin/users", headers=a_hdr)
    assert users_res.status_code == 200
    assert users_res.json()["total"] >= 1

    # Admin analytics & settings update
    analytics_res = await client.get("/api/v1/admin/analytics", headers=a_hdr)
    assert analytics_res.status_code == 200
    assert analytics_res.json()["total_questions"] >= 126

    settings_res = await client.put(
        "/api/v1/admin/settings",
        headers=a_hdr,
        json={"custom_difficulty_levels": ["easy", "medium", "hard", "expert"]},
    )
    assert settings_res.status_code == 200
    assert "expert" in settings_res.json()["custom_difficulty_levels"]


async def _register_verify_login_helper(client, email: str, password: str = "StrongPass!2026"):
    reg = await client.post(
        "/api/v1/auth/register",
        json={"full_name": "Safety Tester", "email": email, "password": password},
    )
    assert reg.status_code == 201
    tok = reg.json()["dev_verification_token"]
    ver = await client.post("/api/v1/auth/verify-email", json={"token": tok})
    assert ver.status_code == 200
    login = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200
    return login.json()


@pytest.mark.asyncio
async def test_background_audio_warning_cancel_and_camera_lock_guard(client, monkeypatch):
    from app.services import proctoring_service
    from computer_vision.models.schemas import FrameAnalysisResult

    auth = await _register_verify_login_helper(client, "audiolock@example.com")
    hdr = {"Authorization": f"Bearer {auth['access_token']}"}

    cv_state = {"ok": True}

    async def _mock_cv(*args, **kwargs):
        if cv_state["ok"]:
            return FrameAnalysisResult(
                camera_ok=True,
                camera_verified_person=True,
                obstruction_detected=False,
                frozen_frame_detected=False,
                lighting_ok=True,
                faces_detected=1,
                face_status="one_face",
                head_pose="facing_screen",
                gaze_status="center",
            )
        return FrameAnalysisResult(
            camera_ok=False,
            camera_verified_person=False,
            obstruction_detected=True,
            frozen_frame_detected=False,
            lighting_ok=False,
            faces_detected=0,
            face_status="camera_error",
            head_pose="unknown",
            gaze_status="unknown",
        )

    monkeypatch.setattr(proctoring_service, "_run_cv_analysis", _mock_cv)

    cam_chk = await client.post("/api/v1/proctoring/camera-check", headers=hdr, json={"frame_base64": "B" * 120})
    assert cam_chk.status_code == 200
    cam_tok = cam_chk.json()["camera_check_token"]

    start = await client.post(
        "/api/v1/exams/start",
        headers=hdr,
        json={
            "category": "general_knowledge",
            "difficulty": "mixed",
            "question_count": 3,
            "duration_minutes": 15,
            "exam_mode": "standard",
            "proctoring_consent": True,
            "webcam_enabled": True,
            "mic_enabled": True,
            "camera_check_token": cam_tok,
        },
    )
    assert start.status_code == 200
    sess = start.json()
    sid = sess["session_id"]
    qid = sess["questions"][0]["question_id"]

    await client.post(
        "/api/v1/proctoring/consent",
        headers=hdr,
        json={"exam_session_id": sid, "camera_permission_granted": True, "monitoring_consent_accepted": True},
    )

    # 1) Camera covered / no face must lock exam and block answer submission with 423
    cv_state["ok"] = False
    bad_frame = await client.post(
        "/api/v1/proctoring/frame",
        headers=hdr,
        json={"exam_session_id": sid, "frame_base64": "C" * 120, "consent_granted": True},
    )
    assert bad_frame.status_code == 200
    assert bad_frame.json()["camera_locked"] is True

    blocked_ans = await client.put(
        f"/api/v1/exams/{sid}/answers",
        headers=hdr,
        json={"question_id": qid, "selected_answer": "a", "time_spent_sec": 5},
    )
    assert blocked_ans.status_code == 423

    # 2) Valid single-face frame unlocks exam so answer saving succeeds
    cv_state["ok"] = True
    good_frame = await client.post(
        "/api/v1/proctoring/frame",
        headers=hdr,
        json={"exam_session_id": sid, "frame_base64": "D" * 120, "consent_granted": True},
    )
    assert good_frame.status_code == 200
    assert good_frame.json()["camera_locked"] is False

    unblocked_ans = await client.put(
        f"/api/v1/exams/{sid}/answers",
        headers=hdr,
        json={"question_id": qid, "selected_answer": "a", "time_spent_sec": 5},
    )
    assert unblocked_ans.status_code == 200

    # 3) Background audio: 1st event warns (1/2), 2nd event immediately cancels & auto-submits (2/2)
    aud1 = await client.post(
        "/api/v1/proctoring/browser-event",
        headers=hdr,
        json={"exam_session_id": sid, "event_type": "background_audio_detected", "details": {"rms_db": -22}},
    )
    assert aud1.status_code == 200
    assert aud1.json()["recommended_action"] == "warning"
    assert aud1.json()["auto_submitted"] is False
    assert aud1.json()["audio_warning_count"] == 1

    aud2 = await client.post(
        "/api/v1/proctoring/browser-event",
        headers=hdr,
        json={"exam_session_id": sid, "event_type": "background_audio_detected", "details": {"rms_db": -19}},
    )
    assert aud2.status_code == 200
    assert aud2.json()["recommended_action"] == "auto_submit"
    assert aud2.json()["auto_submitted"] is True
    assert aud2.json()["audio_warning_count"] == 2

    # Subsequent answer write must be rejected (session ended/flagged)
    after_cancel = await client.put(
        f"/api/v1/exams/{sid}/answers",
        headers=hdr,
        json={"question_id": qid, "selected_answer": "b", "time_spent_sec": 2},
    )
    assert after_cancel.status_code == 409


@pytest.mark.asyncio
async def test_websocket_ticket_and_idor_ownership_guard(client):
    from fastapi import status as fa_status
    from app.api.v1.ws import session_proctoring_ws

    owner = await _register_verify_login_helper(client, "wsowner@example.com")
    other = await _register_verify_login_helper(client, "wsother@example.com")
    o_hdr = {"Authorization": f"Bearer {owner['access_token']}"}
    x_hdr = {"Authorization": f"Bearer {other['access_token']}"}

    start = await client.post(
        "/api/v1/exams/start",
        headers=o_hdr,
        json={
            "category": "general_knowledge",
            "difficulty": "mixed",
            "question_count": 3,
            "duration_minutes": 10,
            "exam_mode": "practice",
            "proctoring_consent": True,
        },
    )
    assert start.status_code == 200
    sid = start.json()["session_id"]

    # Non-admin cannot obtain admin_proctoring WS ticket
    adm_deny = await client.post("/api/v1/auth/ws-ticket?purpose=admin_proctoring", headers=x_hdr)
    assert adm_deny.status_code == 403

    # Other candidate obtains a session ticket but IDOR check closes WebSocket with 1008
    bad_tick = await client.post(
        f"/api/v1/auth/ws-ticket?purpose=session_proctoring&target_id={sid}",
        headers=x_hdr,
    )
    assert bad_tick.status_code == 200
    ticket_x = bad_tick.json()["ticket"]

    class _FakeWS:
        def __init__(self):
            self.closed_code = None
            self.accepted = False
            self.sent = []

        async def close(self, code: int = 1000):
            self.closed_code = code

        async def accept(self):
            self.accepted = True

        async def send_json(self, payload):
            self.sent.append(payload)

        async def receive_text(self):
            from fastapi import WebSocketDisconnect
            raise WebSocketDisconnect()

    ws_attacker = _FakeWS()
    await session_proctoring_ws(ws_attacker, sid, ticket=ticket_x)
    assert ws_attacker.accepted is False
    assert ws_attacker.closed_code == fa_status.WS_1008_POLICY_VIOLATION

    # Owner with single-use ticket connects cleanly
    ok_tick = await client.post(
        f"/api/v1/auth/ws-ticket?purpose=session_proctoring&target_id={sid}",
        headers=o_hdr,
    )
    assert ok_tick.status_code == 200
    ws_owner = _FakeWS()
    await session_proctoring_ws(ws_owner, sid, ticket=ok_tick.json()["ticket"])
    assert ws_owner.accepted is True
    assert ws_owner.sent and ws_owner.sent[0]["type"] == "connected"
