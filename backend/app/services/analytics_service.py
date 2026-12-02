"""Analytics aggregation service for User Dashboard and Admin Control Panel."""

from typing import Any, Dict, List
from app.core.database import get_database
from app.repositories.base import serialize_doc
from app.schemas.common import PERSONALITY_ASSESSMENT_TYPES
from app.services.personality_service import PERSONALITY_BANKS


async def get_user_dashboard_analytics(user_id: str) -> Dict[str, Any]:
    db = get_database()
    results = await db["examination_results"].find({"user_id": user_id}).sort("submitted_at", -1).limit(50).to_list(length=50)
    profiles = await db["personality_profiles"].find({"user_id": user_id}).sort("created_at", -1).limit(30).to_list(length=30)
    active_sess = await db["examination_sessions"].find_one({"user_id": user_id, "status": "in_progress"})
    exam_templates = await db["assessments"].find({"is_active": True}).sort("created_at", -1).limit(12).to_list(length=12)

    total_exams = len(results)
    avg_score = round(sum(r["accuracy_pct"] for r in results) / total_exams, 1) if total_exams else 0.0
    best_score = round(max((r["accuracy_pct"] for r in results), default=0.0), 1)
    avg_pace = (
        round(sum(r.get("avg_time_per_question_sec", 0) for r in results) / total_exams, 1)
        if total_exams
        else 0.0
    )
    clean_exams = sum(
        1
        for r in results
        if r.get("review_status") == "approved" and r.get("proctoring_risk_level", "normal") in {"normal", "low"}
    )
    integrity_clean_rate_pct = round((clean_exams / total_exams) * 100.0, 1) if total_exams else 100.0

    trend = [
        {
            "date": r["submitted_at"].strftime("%b %d"),
            "title": r["assessment_title"][:24],
            "accuracy": r["accuracy_pct"],
            "weighted": r["weighted_score_pct"],
        }
        for r in reversed(results[:12])
    ]

    cat_agg: Dict[str, Dict[str, int]] = {}
    diff_agg: Dict[str, Dict[str, int]] = {}
    for r in results:
        for cm in r.get("category_breakdown", []):
            cat_agg.setdefault(cm["name"], {"total": 0, "correct": 0})
            cat_agg[cm["name"]]["total"] += cm["total"]
            cat_agg[cm["name"]]["correct"] += cm["correct"]
        for dm in r.get("difficulty_breakdown", []):
            key = str(dm.get("name", "")).title()
            diff_agg.setdefault(key, {"total": 0, "correct": 0})
            diff_agg[key]["total"] += dm.get("total", 0)
            diff_agg[key]["correct"] += dm.get("correct", 0)

    category_mastery = [
        {
            "category": name,
            "accuracy": round(v["correct"] / v["total"] * 100.0, 1) if v["total"] else 0.0,
            "attempts": v["total"],
        }
        for name, v in sorted(cat_agg.items(), key=lambda kv: kv[1]["total"], reverse=True)[:10]
    ]

    difficulty_breakdown = [
        {
            "difficulty": lvl,
            "accuracy": round(diff_agg[lvl]["correct"] / diff_agg[lvl]["total"] * 100.0, 1) if diff_agg[lvl]["total"] else 0.0,
            "attempts": diff_agg[lvl]["total"],
        }
        for lvl in ("Easy", "Medium", "Hard")
        if lvl in diff_agg and diff_agg[lvl]["total"] > 0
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

    unique_personality_types = {p.get("assessment_type") for p in profiles}
    milestone_progress = [
        {
            "id": "first_step",
            "title": "First Timed Exam",
            "description": "Complete your first Knowledge or IQ assessment",
            "unlocked": total_exams >= 1,
            "progress_label": f"{min(total_exams, 1)}/1",
            "progress_pct": 100 if total_exams >= 1 else 0,
        },
        {
            "id": "precision_star",
            "title": "High Precision (85%+)",
            "description": "Achieve 85% accuracy or higher in any exam",
            "unlocked": best_score >= 85.0,
            "progress_label": f"{best_score}% / 85%",
            "progress_pct": min(100, int((best_score / 85.0) * 100)) if best_score else 0,
        },
        {
            "id": "self_insight",
            "title": "Behavioral Explorer",
            "description": "Complete 3 different personality inventories",
            "unlocked": len(unique_personality_types) >= 3,
            "progress_label": f"{min(len(unique_personality_types), 3)}/3",
            "progress_pct": min(100, int((len(unique_personality_types) / 3) * 100)),
        },
        {
            "id": "consistent_scholar",
            "title": "Dedicated Scholar",
            "description": "Complete 5 timed Knowledge or IQ assessments",
            "unlocked": total_exams >= 5,
            "progress_label": f"{min(total_exams, 5)}/5",
            "progress_pct": min(100, int((total_exams / 5) * 100)),
        },
    ]

    weakest = sorted(category_mastery, key=lambda c: c["accuracy"])
    recommendations: List[Dict[str, Any]] = []
    if weakest and weakest[0]["accuracy"] < 70:
        recommendations.append(
            {
                "title": f"Strengthen {weakest[0]['category']}",
                "reason": f"Current accuracy is {weakest[0]['accuracy']}%. A focused 10-question practice run is recommended.",
                "category": "general_knowledge",
                "subcategory": weakest[0]["category"],
            }
        )

    next_personality = next(
        (pt for pt in PERSONALITY_ASSESSMENT_TYPES if pt["slug"] not in unique_personality_types),
        PERSONALITY_ASSESSMENT_TYPES[0],
    )
    recommendations.append(
        {
            "title": next_personality["title"],
            "reason": next_personality["description"],
            "category": "personality",
            "personality_type": next_personality["slug"],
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

    recent_personality_history = []
    for p in profiles[:8]:
        traits = p.get("trait_scores") or []
        top_t = max(traits, key=lambda t: t.get("score", 0.0)) if traits else None
        recent_personality_history.append(
            {
                "session_id": p["session_id"],
                "assessment_type": p["assessment_type"],
                "title": p["title"],
                "top_trait": top_t["trait"] if top_t else None,
                "top_score": top_t["score"] if top_t else None,
                "created_at": p["created_at"],
            }
        )

    pers_completed_counts: Dict[str, int] = {}
    for p in profiles:
        slug = p.get("assessment_type", "")
        pers_completed_counts[slug] = pers_completed_counts.get(slug, 0) + 1

    featured_personality = [
        {
            "slug": pt["slug"],
            "title": pt["title"],
            "description": pt["description"],
            "dimensions": pt["dimensions"],
            "item_count": len(PERSONALITY_BANKS.get(pt["slug"], [])),
            "completed_count": pers_completed_counts.get(pt["slug"], 0),
        }
        for pt in PERSONALITY_ASSESSMENT_TYPES
    ]

    return {
        "total_assessments_completed": total_exams + len(profiles),
        "total_knowledge_exams": total_exams,
        "total_personality_profiles": len(profiles),
        "average_score": avg_score,
        "best_score": best_score,
        "avg_time_per_question_sec": avg_pace,
        "integrity_clean_rate_pct": integrity_clean_rate_pct,
        "active_session_id": str(active_sess["_id"]) if active_sess else None,
        "score_trend": trend,
        "category_mastery": category_mastery,
        "difficulty_breakdown": difficulty_breakdown,
        "recent_history": recent_history,
        "recent_personality_history": recent_personality_history,
        "personality_profiles": [serialize_doc(p) for p in profiles[:12]],
        "featured_exams": [serialize_doc(t) for t in exam_templates],
        "featured_personality": featured_personality,
        "achievements": achievements,
        "milestone_progress": milestone_progress,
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
