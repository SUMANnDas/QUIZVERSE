"""Database seeding utilities for curated seed bank, assessment templates, and initial settings."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
from typing import Optional

from app.core.database import get_database
from app.core.logging import get_logger
from app.security.hashing import hash_password
from app.services.question_service import import_question_records

logger = get_logger("quizverse.seed")


async def ensure_default_system_settings() -> None:
    db = get_database()
    existing = await db["system_settings"].find_one({"key": "global"})
    if not existing:
        await db["system_settings"].insert_one(
            {
                "key": "global",
                "single_active_session": True,
                "adaptive_testing_enabled": True,
                "default_proctoring_enabled": True,
                "custom_difficulty_levels": ["easy", "medium", "hard", "expert"],
                "event_dedup_window_seconds": 6,
                "risk_decay_per_minute": 1,
                "auto_pause_threshold": 75,
                "auto_submit_threshold": 90,
                "risk_weights": {
                    "tab_switch": 10,
                    "window_blur": 5,
                    "fullscreen_exit": 10,
                    "copy_attempt": 8,
                    "paste_attempt": 12,
                    "right_click": 4,
                    "print_attempt": 15,
                    "restricted_shortcut": 10,
                    "face_absent_prolonged": 15,
                    "multiple_faces": 30,
                    "device_detected": 35,
                    "camera_interruption": 15,
                    "gaze_away_prolonged": 6,
                    "head_pose_away_prolonged": 6,
                    "background_audio_detected": 20,
                    "mic_permission_revoked": 20,
                    "camera_covered": 25,
                },
                "updated_at": datetime.now(timezone.utc),
            }
        )


def _strict_proctor_policy(fullscreen_required: bool = True, max_fullscreen_exits: int = 4) -> dict:
    return {
        "enabled": True,
        "webcam_required": True,
        "require_camera_presence": True,
        "audio_monitoring_required": True,
        "max_audio_warnings": 2,
        "desktop_only": False,
        "fullscreen_required": fullscreen_required,
        "auto_submit_on_tab_switch": True,
        "max_camera_warnings": 3,
        "max_tab_switches": 1,
        "max_fullscreen_exits": max_fullscreen_exits,
        "auto_submit_on_high_risk": False,
        "high_risk_threshold": 85,
    }


async def ensure_default_assessments() -> None:
    db = get_database()
    now = datetime.now(timezone.utc)
    templates = [
        {
            "title": "Comprehensive General Knowledge Benchmark",
            "slug": "gk-comprehensive-benchmark",
            "description": "Balanced assessment spanning World & Indian GK, Science, History, Technology, Geography, and Current Affairs.",
            "category": "general_knowledge",
            "subcategories": ["World General Knowledge", "Indian General Knowledge", "Science", "Technology", "History", "Geography"],
            "default_difficulty": "mixed",
            "question_count": 15,
            "duration_minutes": 20,
            "adaptive_enabled": False,
            "difficulty_distribution": {"easy": 30, "medium": 40, "hard": 30},
            "show_explanations_on_submit": True,
            "allow_resume": True,
            "proctoring_policy": _strict_proctor_policy(fullscreen_required=True, max_fullscreen_exits=4),
            "is_active": True,
            "is_seed": True,
            "created_at": now,
        },
        {
            "title": "Adaptive IQ & Cognitive Reasoning Suite",
            "slug": "adaptive-iq-reasoning-suite",
            "description": "Adaptive examination calibrating question difficulty in real time across Logical, Numerical, Spatial, and Pattern Reasoning.",
            "category": "iq_reasoning",
            "subcategories": ["Logical Reasoning", "Numerical Reasoning", "Pattern Recognition", "Spatial Reasoning", "Sequence Completion", "Analytical Reasoning"],
            "default_difficulty": "medium",
            "question_count": 12,
            "duration_minutes": 20,
            "adaptive_enabled": True,
            "difficulty_distribution": {"easy": 25, "medium": 50, "hard": 25},
            "show_explanations_on_submit": True,
            "allow_resume": True,
            "proctoring_policy": _strict_proctor_policy(fullscreen_required=True, max_fullscreen_exits=3),
            "is_active": True,
            "is_seed": True,
            "created_at": now,
        },
        {
            "title": "Computer Science & Technology Mastery",
            "slug": "cs-tech-mastery",
            "description": "Technical general knowledge evaluating Computer Science fundamentals, algorithms, networking, and emerging technology.",
            "category": "general_knowledge",
            "subcategories": ["Computer Science", "Technology", "Science"],
            "default_difficulty": "medium",
            "question_count": 10,
            "duration_minutes": 15,
            "adaptive_enabled": False,
            "difficulty_distribution": {"easy": 30, "medium": 40, "hard": 30},
            "show_explanations_on_submit": True,
            "allow_resume": True,
            "proctoring_policy": _strict_proctor_policy(fullscreen_required=True, max_fullscreen_exits=4),
            "is_active": True,
            "is_seed": True,
            "created_at": now,
        },
        {
            "title": "Science, Physics & Modern Tech Discovery",
            "slug": "gk-science-space-discovery",
            "description": "Focused evaluation spanning fundamental Science, physics, chemistry, cryptography, and modern systems technology.",
            "category": "general_knowledge",
            "subcategories": ["Science", "Technology", "Computer Science"],
            "default_difficulty": "mixed",
            "question_count": 12,
            "duration_minutes": 15,
            "adaptive_enabled": False,
            "difficulty_distribution": {"easy": 30, "medium": 40, "hard": 30},
            "show_explanations_on_submit": True,
            "allow_resume": True,
            "proctoring_policy": _strict_proctor_policy(fullscreen_required=True, max_fullscreen_exits=4),
            "is_active": True,
            "is_seed": True,
            "created_at": now,
        },
        {
            "title": "World History, Geography & Cultural Heritage",
            "slug": "gk-history-geography-heritage",
            "description": "Cross-disciplinary humanities exam exploring civilizations, world landmarks, physical geography, art, and architecture.",
            "category": "general_knowledge",
            "subcategories": ["History", "Geography", "Art and Culture"],
            "default_difficulty": "mixed",
            "question_count": 12,
            "duration_minutes": 18,
            "adaptive_enabled": False,
            "difficulty_distribution": {"easy": 30, "medium": 40, "hard": 30},
            "show_explanations_on_submit": True,
            "allow_resume": True,
            "proctoring_policy": _strict_proctor_policy(fullscreen_required=True, max_fullscreen_exits=4),
            "is_active": True,
            "is_seed": True,
            "created_at": now,
        },
        {
            "title": "Indian & World General Knowledge Sprint",
            "slug": "gk-india-world-affairs",
            "description": "Fast-paced general awareness assessment combining Indian heritage, global landmarks, treaties, and space milestones.",
            "category": "general_knowledge",
            "subcategories": ["Indian General Knowledge", "World General Knowledge", "Current Affairs"],
            "default_difficulty": "mixed",
            "question_count": 12,
            "duration_minutes": 15,
            "adaptive_enabled": False,
            "difficulty_distribution": {"easy": 35, "medium": 40, "hard": 25},
            "show_explanations_on_submit": True,
            "allow_resume": True,
            "proctoring_policy": _strict_proctor_policy(fullscreen_required=True, max_fullscreen_exits=4),
            "is_active": True,
            "is_seed": True,
            "created_at": now,
        },
        {
            "title": "Politics, Economy & Global Affairs",
            "slug": "gk-economy-civic-sports",
            "description": "Evaluates macroeconomic literacy, public policy, global institutions, current events, and international athletics.",
            "category": "general_knowledge",
            "subcategories": ["Politics and Economy", "Current Affairs", "Sports"],
            "default_difficulty": "medium",
            "question_count": 12,
            "duration_minutes": 16,
            "adaptive_enabled": False,
            "difficulty_distribution": {"easy": 30, "medium": 40, "hard": 30},
            "show_explanations_on_submit": True,
            "allow_resume": True,
            "proctoring_policy": _strict_proctor_policy(fullscreen_required=True, max_fullscreen_exits=4),
            "is_active": True,
            "is_seed": True,
            "created_at": now,
        },
        {
            "title": "Quantitative & Mathematical Aptitude Challenge",
            "slug": "iq-quantitative-math-challenge",
            "description": "Precision quantitative assessment testing percentages, rates, probability, algebra, and numerical progression.",
            "category": "iq_reasoning",
            "subcategories": ["Numerical Reasoning", "Mathematical Aptitude", "Sequence Completion"],
            "default_difficulty": "mixed",
            "question_count": 12,
            "duration_minutes": 18,
            "adaptive_enabled": False,
            "difficulty_distribution": {"easy": 25, "medium": 45, "hard": 30},
            "show_explanations_on_submit": True,
            "allow_resume": True,
            "proctoring_policy": _strict_proctor_policy(fullscreen_required=True, max_fullscreen_exits=4),
            "is_active": True,
            "is_seed": True,
            "created_at": now,
        },
        {
            "title": "Logical, Analytical & Critical Thinking Suite",
            "slug": "iq-logic-critical-reasoning",
            "description": "Adaptive cognitive assessment challenging deductive logic, multi-constraint puzzles, causal critique, and problem solving.",
            "category": "iq_reasoning",
            "subcategories": ["Logical Reasoning", "Analytical Reasoning", "Critical Thinking", "Problem Solving"],
            "default_difficulty": "medium",
            "question_count": 12,
            "duration_minutes": 20,
            "adaptive_enabled": True,
            "difficulty_distribution": {"easy": 25, "medium": 50, "hard": 25},
            "show_explanations_on_submit": True,
            "allow_resume": True,
            "proctoring_policy": _strict_proctor_policy(fullscreen_required=True, max_fullscreen_exits=3),
            "is_active": True,
            "is_seed": True,
            "created_at": now,
        },
        {
            "title": "Spatial, Pattern & Verbal IQ Olympiad",
            "slug": "iq-spatial-pattern-verbal",
            "description": "Visual-spatial geometry, matrix sequences, and high-precision verbal analogies calibrated dynamically as you progress.",
            "category": "iq_reasoning",
            "subcategories": ["Spatial Reasoning", "Pattern Recognition", "Verbal Reasoning"],
            "default_difficulty": "medium",
            "question_count": 12,
            "duration_minutes": 18,
            "adaptive_enabled": True,
            "difficulty_distribution": {"easy": 30, "medium": 40, "hard": 30},
            "show_explanations_on_submit": True,
            "allow_resume": True,
            "proctoring_policy": _strict_proctor_policy(fullscreen_required=True, max_fullscreen_exits=4),
            "is_active": True,
            "is_seed": True,
            "created_at": now,
        },
        {
            "title": "Indian Polity, Constitution & Civic Heritage",
            "slug": "gk-indian-polity-constitution",
            "description": "Comprehensive national civics paper spanning Constitutional Articles, electoral institutions, economic policy, and historical milestones.",
            "category": "general_knowledge",
            "subcategories": ["Indian General Knowledge", "Politics and Economy", "History"],
            "default_difficulty": "mixed",
            "question_count": 14,
            "duration_minutes": 18,
            "adaptive_enabled": False,
            "difficulty_distribution": {"easy": 30, "medium": 40, "hard": 30},
            "show_explanations_on_submit": True,
            "allow_resume": True,
            "proctoring_policy": _strict_proctor_policy(fullscreen_required=True, max_fullscreen_exits=4),
            "is_active": True,
            "is_seed": True,
            "created_at": now,
        },
        {
            "title": "World Geography, Oceans & Cultural Capitals",
            "slug": "gk-world-geography-capitals",
            "description": "Global awareness paper spanning physical geography, straits, deserts, UNESCO monuments, and fine arts heritage.",
            "category": "general_knowledge",
            "subcategories": ["Geography", "World General Knowledge", "Art and Culture"],
            "default_difficulty": "mixed",
            "question_count": 14,
            "duration_minutes": 18,
            "adaptive_enabled": False,
            "difficulty_distribution": {"easy": 30, "medium": 45, "hard": 25},
            "show_explanations_on_submit": True,
            "allow_resume": True,
            "proctoring_policy": _strict_proctor_policy(fullscreen_required=True, max_fullscreen_exits=4),
            "is_active": True,
            "is_seed": True,
            "created_at": now,
        },
        {
            "title": "Cybersecurity, AI Policy & Systems Engineering GK",
            "slug": "gk-cybersecurity-ai-systems",
            "description": "Applied digital literacy evaluation covering network protocols, algorithms, TLS/CSP security headers, and global AI governance.",
            "category": "general_knowledge",
            "subcategories": ["Computer Science", "Technology", "Current Affairs"],
            "default_difficulty": "hard",
            "question_count": 14,
            "duration_minutes": 20,
            "adaptive_enabled": False,
            "difficulty_distribution": {"easy": 20, "medium": 40, "hard": 40},
            "show_explanations_on_submit": True,
            "allow_resume": True,
            "proctoring_policy": _strict_proctor_policy(fullscreen_required=True, max_fullscreen_exits=3),
            "is_active": True,
            "is_seed": True,
            "created_at": now,
        },
        {
            "title": "Executive Verbal & Critical Evaluation Paper",
            "slug": "iq-executive-verbal-critical",
            "description": "Structured adaptive reasoning exam testing statistical fallacies, causal confounding, analogies, and formal deductive logic.",
            "category": "iq_reasoning",
            "subcategories": ["Verbal Reasoning", "Critical Thinking", "Analytical Reasoning"],
            "default_difficulty": "medium",
            "question_count": 14,
            "duration_minutes": 20,
            "adaptive_enabled": True,
            "difficulty_distribution": {"easy": 20, "medium": 45, "hard": 35},
            "show_explanations_on_submit": True,
            "allow_resume": True,
            "proctoring_policy": _strict_proctor_policy(fullscreen_required=True, max_fullscreen_exits=3),
            "is_active": True,
            "is_seed": True,
            "created_at": now,
        },
        {
            "title": "3D Spatial & Visual Matrix Reasoning Lab",
            "slug": "iq-visual-spatial-lab",
            "description": "Visual diagram transformation, balance scale deductions, geometric prism properties, and recursive pattern progression.",
            "category": "iq_reasoning",
            "subcategories": ["Spatial Reasoning", "Pattern Recognition", "Sequence Completion"],
            "default_difficulty": "medium",
            "question_count": 14,
            "duration_minutes": 20,
            "adaptive_enabled": True,
            "difficulty_distribution": {"easy": 25, "medium": 45, "hard": 30},
            "show_explanations_on_submit": True,
            "allow_resume": True,
            "proctoring_policy": _strict_proctor_policy(fullscreen_required=True, max_fullscreen_exits=3),
            "is_active": True,
            "is_seed": True,
            "created_at": now,
        },
        {
            "title": "Full-Spectrum Cognitive & Aptitude Marathon",
            "slug": "iq-full-cognitive-marathon",
            "description": "Flagship long-form adaptive benchmark spanning quantitative speed, knights-and-knaves logic, puzzles, and pattern synthesis.",
            "category": "iq_reasoning",
            "subcategories": [
                "Numerical Reasoning",
                "Logical Reasoning",
                "Mathematical Aptitude",
                "Problem Solving",
                "Critical Thinking",
                "Pattern Recognition",
            ],
            "default_difficulty": "mixed",
            "question_count": 18,
            "duration_minutes": 25,
            "adaptive_enabled": True,
            "difficulty_distribution": {"easy": 25, "medium": 45, "hard": 30},
            "show_explanations_on_submit": True,
            "allow_resume": True,
            "proctoring_policy": _strict_proctor_policy(fullscreen_required=True, max_fullscreen_exits=3),
            "is_active": True,
            "is_seed": True,
            "created_at": now,
        },
    ]

    for tpl in templates:
        set_on_insert = {k: v for k, v in tpl.items() if k != "proctoring_policy"}
        await db["assessments"].update_one(
            {"slug": tpl["slug"]},
            {"$set": {"proctoring_policy": tpl["proctoring_policy"]}, "$setOnInsert": set_on_insert},
            upsert=True,
        )


async def seed_curated_questions_if_empty() -> int:
    db = get_database()
    dataset_path = Path(__file__).resolve().parents[3] / "datasets" / "processed" / "gk_iq_seed.json"
    if not dataset_path.exists():
        logger.warning("Seed dataset file missing", extra={"extra_data": {"path": str(dataset_path)}})
        return 0
    records = json.loads(dataset_path.read_text(encoding="utf-8"))
    seed_count = await db["questions"].count_documents({"is_seed": True})
    if seed_count >= len(records):
        return 0
    res = await import_question_records(records, source_label="curated_seed_bank", is_seed=True)
    logger.info("Seeded curated questions", extra={"extra_data": {"imported": res.imported_count}})
    return res.imported_count


async def seed_admin_account_from_env(admin_email: Optional[str] = None, admin_password: Optional[str] = None) -> None:
    """Create initial admin account only when explicitly invoked with credentials from env/CLI."""
    email = (admin_email or os.getenv("SEED_ADMIN_EMAIL") or os.getenv("ADMIN_EMAIL") or "").strip().lower()
    password = admin_password or os.getenv("SEED_ADMIN_PASSWORD") or ""
    if not email or not password:
        return
    db = get_database()
    existing = await db["users"].find_one({"email": email})
    if existing:
        return
    now = datetime.now(timezone.utc)
    await db["users"].insert_one(
        {
            "full_name": "QUIZVERSE Administrator",
            "email": email,
            "password_hash": hash_password(password),
            "role": "admin",
            "status": "active",
            "email_verified": True,
            "verification_token_hash": None,
            "verification_expires_at": None,
            "password_reset_token_hash": None,
            "password_reset_expires_at": None,
            "failed_login_attempts": 0,
            "locked_until": None,
            "bio": "Platform Administrator",
            "organization": "QUIZVERSE",
            "preferred_difficulty": "medium",
            "created_at": now,
            "updated_at": now,
            "last_login_at": None,
            "is_seed": True,
        }
    )
    logger.info("Seeded initial administrator account", extra={"extra_data": {"email": email}})
