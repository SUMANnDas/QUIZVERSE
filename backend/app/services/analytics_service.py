"""Analytics aggregation service for User Dashboard and Admin Control Panel."""

from typing import Any, Dict, List
from app.core.database import get_database
from app.repositories.base import serialize_doc


async def get_user_dashboard_analytics(user_id: str) -> Dict[str, Any]:
    db = get_database()
    results = await db["examination_results"].find({"user_id": user_id}).sort("submitted_at", -1).limit(50).to_list(length=50)
    profiles = await db["personality_profiles"].find({"user_id": user_id}).sort("created_at", -1).limit(20).to_list(length=20)
    active_sess = await db["examination_sessions"].find_one({"user_id": user_id, "status": "in_progress"})

    total_exams = len(results)
    avg_score = round(sum(r["accuracy_pct"] for r in results) / total_exams, 1) if total_exams else 0.0
    best_score = round(max((r["accuracy_pct"] for r in results), default=0.0), 1)

    trend = [
        {
            "date": r["submitted_at"].strftime("%b %d"),
            "title": r["assessment_title"][:22],
            "accuracy": r["accuracy_pct"],
            "weighted": r["weighted_score_pct"],
        }
        for r in reversed(results[:12])
    ]

    cat_agg: Dict[str, Dict[str, int]] = {}
    for r in results:
        for cm in r.get("category_breakdown", []):
            cat_agg.setdefault(cm["name"], {"total": 0, "correct": 0})
            cat_agg[cm["name"]]["total"] += cm["total"]
            cat_agg[cm["name"]]["correct"] += cm["correct"]

    category_mastery = [
        {
            "category": name,
            "accuracy": round(v["correct"] / v["total"] * 100.0, 1) if v["total"] else 0.0,
            "attempts": v["total"],
        }
        for name, v in sorted(cat_agg.items(), key=lambda kv: kv[1]["total"], reverse=True)[:8]
    ]

    achievements: List[Dict[str, Any]] = []
    if total_exams >= 1:
        achievements.append({"id": "first_step", "title": "First Assessment", "description": "Completed your first knowledge or IQ exam."})
    if best_score >= 85.0:
        achievements.append({"id": "precision_star", "title": "High Precision", "description": "Scored 85%+ accuracy on a timed examination."})
    if len(profiles) >= 1:
        achievements.append({"id": "self_insight", "title": "Self Reflection", "description": "Generated a behavioral personality profile."})
    if total_exams >= 5:
        achievements.append({"id": "consistent_scholar", "title": "Consistent Learner", "description": "Completed 5+ timed assessments."})

    # Recommend weakest category or starter assessments
    weakest = sorted(category_mastery, key=lambda c: c["accuracy"])
    recommendations = []
    if weakest and weakest[0]["accuracy"] < 70:
        recommendations.append(
            {
                "title": f"Strengthen {weakest[0]['category']}",
                "reason": f"Current accuracy is {weakest[0]['accuracy']}%. A focused 10-question practice run is recommended.",
                "category": "general_knowledge",
                "subcategory": weakest[0]["category"],
            }
        )
    if not profiles:
        recommendations.append(
            {
                "title": "Big Five Personality Self-Assessment",
                "reason": "Build your baseline cognitive & workplace reflection profile.",
                "category": "personality",
                "personality_type": "big_five",
            }
        )
    recommendations.append(
        {
            "title": "Adaptive IQ & Logical Reasoning",
            "reason": "Dynamically calibrates difficulty across Logical, Numerical, and Spatial tasks.",
            "category": "iq_reasoning",
            "exam_mode": "adaptive",
        }
    )

    recent_history = [
        {
            "session_id": r["session_id"],
            "title": r["assessment_title"],
            "category": r["category"],
            "accuracy_pct": r["accuracy_pct"],
            "weighted_score_pct": r["weighted_score_pct"],
            "review_status": r["review_status"],
            "submitted_at": r["submitted_at"],
        }
        for r in results[:8]
    ]

    return {
        "total_assessments_completed": total_exams + len(profiles),
        "total_knowledge_exams": total_exams,
        "total_personality_profiles": len(profiles),
        "average_score": avg_score,
        "best_score": best_score,
        "active_session_id": str(active_sess["_id"]) if active_sess else None,
        "score_trend": trend,
        "category_mastery": category_mastery,
        "recent_history": recent_history,
        "personality_profiles": [serialize_doc(p) for p in profiles[:5]],
        "achievements": achievements,
        "recommendations": recommendations,
    }


async def get_admin_analytics() -> Dict[str, Any]:
    db = get_database()
    total_users = await db["users"].count_documents({})
    active_exams = await db["examination_sessions"].count_documents({"status": "in_progress"})
    completed_exams = await db["examination_results"].count_documents({})
    completed_personality = await db["personality_profiles"].count_documents({})
    total_questions = await db["questions"].count_documents({})
    pending_questions = await db["questions"].count_documents({"validation_status": "pending_review"})
    total_violations = await db["proctoring_events"].count_documents({})
    high_risk_sessions = await db["proctoring_sessions"].count_documents({"risk_level": "high"})

    results = await db["examination_results"].find({}, {"accuracy_pct": 1, "category": 1}).limit(500).to_list(length=500)
    avg_score = round(sum(r["accuracy_pct"] for r in results) / len(results), 1) if results else 0.0

    # Score distribution histogram
    buckets = {"0-39%": 0, "40-59%": 0, "60-79%": 0, "80-100%": 0}
    cat_counts: Dict[str, int] = {"general_knowledge": 0, "iq_reasoning": 0, "personality": completed_personality}
    for r in results:
        acc = r["accuracy_pct"]
        if acc < 40:
            buckets["0-39%"] += 1
        elif acc < 60:
            buckets["40-59%"] += 1
        elif acc < 80:
            buckets["60-79%"] += 1
        else:
            buckets["80-100%"] += 1
        c = r.get("category", "general_knowledge")
        cat_counts[c] = cat_counts.get(c, 0) + 1

    # Violation breakdown by type
    ev_docs = await db["proctoring_events"].find({}, {"event_type": 1}).limit(1000).to_list(length=1000)
    ev_counts: Dict[str, int] = {}
    for e in ev_docs:
        et = e["event_type"]
        ev_counts[et] = ev_counts.get(et, 0) + 1

    return {
        "total_users": total_users,
        "active_examinations": active_exams,
        "completed_assessments": completed_exams + completed_personality,
        "average_score": avg_score,
        "total_questions": total_questions,
        "pending_question_reviews": pending_questions,
        "total_proctoring_events": total_violations,
        "high_risk_sessions": high_risk_sessions,
        "category_popularity": [{"name": k.replace("_", " ").title(), "count": v} for k, v in cat_counts.items()],
        "score_distribution": [{"range": k, "count": v} for k, v in buckets.items()],
        "violation_statistics": [{"type": k.replace("_", " ").title(), "count": v} for k, v in sorted(ev_counts.items(), key=lambda x: x[1], reverse=True)[:8]],
    }
