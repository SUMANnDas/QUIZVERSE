"""Proctoring risk scoring, browser event processing, and administrator governance tests."""

import base64
import cv2
import numpy as np
import pytest
from tests.test_auth_and_security import _register_and_verify


def _sample_jpg_b64() -> str:
    img = np.full((240, 320, 3), 130, dtype=np.uint8)
    ok, buf = cv2.imencode(".jpg", img)
    assert ok
    return "data:image/jpeg;base64," + base64.b64encode(buf.tobytes()).decode("ascii")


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

    # Report browser violation events
    ev1 = await client.post(
        "/api/v1/proctoring/browser-event",
        headers=u_hdr,
        json={"exam_session_id": exam_id, "event_type": "tab_switch", "details": {"count": 1}},
    )
    assert ev1.status_code == 200
    assert ev1.json()["logged"] is True
    assert ev1.json()["risk_score"] == 10

    # Immediate duplicate tab_switch within dedup window is deduplicated
    ev_dup = await client.post(
        "/api/v1/proctoring/browser-event",
        headers=u_hdr,
        json={"exam_session_id": exam_id, "event_type": "tab_switch"},
    )
    assert ev_dup.status_code == 200
    assert ev_dup.json().get("deduplicated") is True

    # Different violation type adds points
    ev2 = await client.post(
        "/api/v1/proctoring/browser-event",
        headers=u_hdr,
        json={"exam_session_id": exam_id, "event_type": "fullscreen_exit"},
    )
    assert ev2.status_code == 200
    assert ev2.json()["risk_score"] == 20
    assert ev2.json()["risk_level"] == "low"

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
