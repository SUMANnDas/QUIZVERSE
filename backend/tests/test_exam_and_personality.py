"""Examination engine, adaptive routing, answer-key protection, server scoring, timer, and personality tests."""

from datetime import datetime, timedelta, timezone
from bson import ObjectId
import pytest

from app.core.database import get_database
from tests.test_auth_and_security import _register_and_verify


@pytest.mark.asyncio
async def test_exam_engine_answer_key_protection_scoring_and_duplicate_submit(client):
    tokens = await _register_and_verify(client, "examtaker@example.com")
    hdr = {"Authorization": f"Bearer {tokens['access_token']}"}

    # Start standard exam
    start = await client.post(
        "/api/v1/exams/start",
        headers=hdr,
        json={
            "category": "general_knowledge",
            "difficulty": "mixed",
            "question_count": 5,
            "duration_minutes": 10,
            "exam_mode": "standard",
            "proctoring_consent": True,
        },
    )
    assert start.status_code == 200
    sess = start.json()
    session_id = sess["session_id"]
    assert len(sess["questions"]) == 5

    # Verify ZERO answer keys or explanations are exposed to exam-taker!
    for q in sess["questions"]:
        assert "correct_answer" not in q
        assert "explanation" not in q

    # Answer first 3 questions using real keys from DB to verify exact server-side scoring
    db = get_database()
    for idx, q in enumerate(sess["questions"][:3]):
        q_doc = await db["questions"].find_one({"_id": ObjectId(q["question_id"])})
        save = await client.put(
            f"/api/v1/exams/{session_id}/answers",
            headers=hdr,
            json={
                "question_id": q["question_id"],
                "selected_answer": q_doc["correct_answer"],
                "marked_for_review": idx == 0,
                "time_spent_sec": 12,
            },
        )
        assert save.status_code == 200
        assert save.json()["saved"] is True

    # Submit examination
    sub = await client.post(f"/api/v1/exams/{session_id}/submit", headers=hdr, json={"auto_submitted": False})
    assert sub.status_code == 200
    res = sub.json()
    assert res["total_questions"] == 5
    assert res["correct_count"] == 3
    assert res["unanswered_count"] == 2
    assert res["accuracy_pct"] == 60.0

    # Duplicate submission must NOT create a second result record
    sub_dup = await client.post(f"/api/v1/exams/{session_id}/submit", headers=hdr, json={"auto_submitted": False})
    assert sub_dup.status_code == 200
    assert await db["examination_results"].count_documents({"session_id": session_id}) == 1

    # Modifying answers after submission must fail with 409
    late_save = await client.put(
        f"/api/v1/exams/{session_id}/answers",
        headers=hdr,
        json={"question_id": sess["questions"][0]["question_id"], "selected_answer": "a"},
    )
    assert late_save.status_code == 409

    # PDF export returns valid PDF bytes
    pdf = await client.get(f"/api/v1/exams/{session_id}/result/pdf", headers=hdr)
    assert pdf.status_code == 200
    assert pdf.headers["content-type"].startswith("application/pdf")
    assert pdf.content[:4] == b"%PDF"


@pytest.mark.asyncio
async def test_adaptive_exam_routing_and_server_timer_expiry(client):
    tokens = await _register_and_verify(client, "adaptive@example.com")
    hdr = {"Authorization": f"Bearer {tokens['access_token']}"}

    start = await client.post(
        "/api/v1/exams/start",
        headers=hdr,
        json={
            "category": "iq_reasoning",
            "difficulty": "medium",
            "question_count": 4,
            "duration_minutes": 10,
            "exam_mode": "adaptive",
            "proctoring_consent": True,
        },
    )
    assert start.status_code == 200
    sess = start.json()
    session_id = sess["session_id"]
    assert len(sess["questions"]) == 1  # Adaptive delivers frontier question one-by-one

    db = get_database()
    q1 = sess["questions"][0]
    q1_doc = await db["questions"].find_one({"_id": ObjectId(q1["question_id"])})

    # Answer Q1 correctly -> difficulty should step up to hard!
    s1 = await client.put(
        f"/api/v1/exams/{session_id}/answers",
        headers=hdr,
        json={"question_id": q1["question_id"], "selected_answer": q1_doc["correct_answer"], "time_spent_sec": 10},
    )
    assert s1.status_code == 200
    assert s1.json()["current_difficulty"] == "hard"
    assert s1.json()["adaptive_next_question"] is not None

    # Another user trying to access this session must get 403
    other_tokens = await _register_and_verify(client, "intruder@example.com")
    other_hdr = {"Authorization": f"Bearer {other_tokens['access_token']}"}
    hijack = await client.get(f"/api/v1/exams/{session_id}", headers=other_hdr)
    assert hijack.status_code == 403

    # Force server expiry timestamp into the past -> fetching or saving auto-submits as expired
    await db["examination_sessions"].update_one(
        {"_id": ObjectId(session_id)},
        {"$set": {"expires_at": datetime.now(timezone.utc) - timedelta(seconds=5)}},
    )
    expired_save = await client.put(
        f"/api/v1/exams/{session_id}/answers",
        headers=hdr,
        json={"question_id": s1.json()["adaptive_next_question"]["question_id"], "selected_answer": "wrong"},
    )
    assert expired_save.status_code == 409


@pytest.mark.asyncio
async def test_personality_assessment_reverse_scoring_and_non_clinical_report(client):
    tokens = await _register_and_verify(client, "pers@example.com")
    hdr = {"Authorization": f"Bearer {tokens['access_token']}"}

    start = await client.post("/api/v1/personality/start", headers=hdr, json={"assessment_type": "big_five"})
    assert start.status_code == 200
    sess = start.json()
    sid = sess["session_id"]
    assert "not as a medical diagnosis" in sess["disclaimer"]

    # Incomplete submit must fail with 400
    early = await client.post(f"/api/v1/personality/{sid}/submit", headers=hdr)
    assert early.status_code == 400

    # Answer all 10 items: forward items = 5, reverse items = 1 -> all Big Five traits should normalize to 100.0!
    from app.services.personality_service import PERSONALITY_BANKS

    bank_map = {it["item_id"]: it for it in PERSONALITY_BANKS["big_five"]}
    for item in sess["items"]:
        val = 1 if bank_map[item["item_id"]]["reverse"] else 5
        r = await client.put(
            f"/api/v1/personality/{sid}/responses",
            headers=hdr,
            json={"item_id": item["item_id"], "likert_value": val},
        )
        assert r.status_code == 200

    # Verify personality session can be fetched/resumed before submit
    resumed = await client.get(f"/api/v1/personality/{sid}", headers=hdr)
    assert resumed.status_code == 200
    assert resumed.json()["responses"]["bf_1"] in (1, 5)

    sub = await client.post(f"/api/v1/personality/{sid}/submit", headers=hdr)
    assert sub.status_code == 200
    profile = sub.json()
    assert len(profile["trait_scores"]) == 5
    for ts in profile["trait_scores"]:
        assert ts["score"] == 100.0
        assert ts["band"] == "High"

    pdf = await client.get(f"/api/v1/personality/{sid}/profile/pdf", headers=hdr)
    assert pdf.status_code == 200
    assert pdf.content[:4] == b"%PDF"


@pytest.mark.asyncio
async def test_expanded_assessments_subcategories_and_dashboard_analytics(client):
    tokens = await _register_and_verify(client, "cataloguser@example.com")
    hdr = {"Authorization": f"Bearer {tokens['access_token']}"}

    # Verify all 12 personality frameworks and 189 seed questions
    catalog = await client.get("/api/v1/assessments/catalog")
    assert catalog.status_code == 200
    p_types = catalog.json()["personality_assessments"]
    assert len(p_types) == 12
    assert {p["slug"] for p in p_types} >= {"learning_style", "stress_resilience", "creativity_innovation", "conflict_negotiation"}

    # Verify all 10 curated GK & IQ assessment templates exist
    templates = await client.get("/api/v1/assessments/", headers=hdr)
    assert templates.status_code == 200
    tpl_list = templates.json()
    assert len(tpl_list) >= 10

    # Verify template-specific subcategory filtering (History/Geography/Culture)
    hist_tpl = next(t for t in tpl_list if t["slug"] == "gk-history-geography-heritage")
    start = await client.post(
        "/api/v1/exams/start",
        headers=hdr,
        json={
            "assessment_id": hist_tpl["id"],
            "category": hist_tpl["category"],
            "difficulty": "mixed",
            "question_count": hist_tpl["question_count"],
            "duration_minutes": hist_tpl["duration_minutes"],
            "exam_mode": "standard",
            "proctoring_consent": True,
        },
    )
    assert start.status_code == 200
    sess = start.json()
    assert {q["subcategory"] for q in sess["questions"]}.issubset({"History", "Geography", "Art and Culture"})

    # Finish exam & complete one of the new personality inventories
    await client.post(f"/api/v1/exams/{sess['session_id']}/submit", headers=hdr, json={"auto_submitted": False})

    p_start = await client.post("/api/v1/personality/start", headers=hdr, json={"assessment_type": "learning_style"})
    assert p_start.status_code == 200
    psess = p_start.json()
    for item in psess["items"]:
        await client.put(
            f"/api/v1/personality/{psess['session_id']}/responses",
            headers=hdr,
            json={"item_id": item["item_id"], "likert_value": 4},
        )
    p_sub = await client.post(f"/api/v1/personality/{psess['session_id']}/submit", headers=hdr)
    assert p_sub.status_code == 200

    dash = await client.get("/api/v1/analytics/dashboard", headers=hdr)
    assert dash.status_code == 200
    djson = dash.json()
    assert djson["total_knowledge_exams"] == 1
    assert djson["total_personality_profiles"] == 1
    assert len(djson["featured_exams"]) >= 10
    assert len(djson["featured_personality"]) == 12
    assert len(djson["recent_personality_history"]) == 1
    assert len(djson["difficulty_breakdown"]) >= 1
    assert len(djson["milestone_progress"]) == 4
