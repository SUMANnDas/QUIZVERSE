"""MongoDB connection manager, 15 collections, schema validation, indexes, and transaction helper."""

from typing import Any, Awaitable, Callable, Dict, Optional, TypeVar
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from pymongo import ASCENDING, DESCENDING, IndexModel
from pymongo.errors import OperationFailure

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger("quizverse.database")
T = TypeVar("T")

COLLECTIONS = (
    "users",
    "refresh_tokens",
    "assessments",
    "questions",
    "examination_sessions",
    "examination_answers",
    "examination_results",
    "personality_responses",
    "personality_profiles",
    "proctoring_sessions",
    "proctoring_events",
    "audit_logs",
    "notifications",
    "question_sources",
    "system_settings",
    "shared_links",
)

COLLECTION_VALIDATORS: Dict[str, Dict[str, Any]] = {
    "users": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["email", "password_hash", "role", "status", "created_at"],
            "properties": {
                "email": {"bsonType": "string"},
                "role": {"enum": ["user", "admin"]},
                "status": {"enum": ["active", "suspended", "pending_verification"]},
            },
        }
    },
    "questions": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": [
                "statement",
                "category",
                "subcategory",
                "difficulty",
                "question_type",
                "validation_status",
            ],
            "properties": {
                "category": {"enum": ["general_knowledge", "iq_reasoning"]},
                "question_type": {
                    "enum": [
                        "single_choice",
                        "multiple_select",
                        "true_false",
                        "numerical",
                        "sequence",
                        "image_based",
                        "logical_puzzle",
                    ]
                },
                "validation_status": {"enum": ["verified", "pending_review", "rejected"]},
            },
        }
    },
    "examination_sessions": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["user_id", "category", "status", "started_at", "expires_at"],
            "properties": {
                "status": {"enum": ["in_progress", "paused", "submitted", "expired", "invalidated"]},
            },
        }
    },
}


class DatabaseManager:
    """Manages lifecycle of the Motor client and database handle."""

    client: Optional[AsyncIOMotorClient] = None
    db: Optional[AsyncIOMotorDatabase] = None
    supports_transactions: bool = False


db_manager = DatabaseManager()


async def connect_to_mongo() -> AsyncIOMotorDatabase:
    """Initialize MongoDB client, verify connectivity, and configure collections/indexes."""
    settings = get_settings()
    client = AsyncIOMotorClient(
        settings.MONGODB_URI,
        serverSelectionTimeoutMS=5000,
        uuidRepresentation="standard",
    )
    db = client[settings.MONGODB_DB_NAME]
    await client.admin.command("ping")

    # Detect whether deployment supports multi-document ACID transactions (replica set / mongos)
    try:
        hello = await client.admin.command("hello")
        db_manager.supports_transactions = bool(hello.get("setName") or hello.get("msg") == "isdbgrid")
    except Exception:
        db_manager.supports_transactions = False

    db_manager.client = client
    db_manager.db = db
    await ensure_indexes_and_validators(db)
    logger.info(
        "Connected to MongoDB",
        extra={"extra_data": {"db": settings.MONGODB_DB_NAME, "transactions": db_manager.supports_transactions}},
    )
    return db


async def close_mongo_connection() -> None:
    """Close Motor client gracefully."""
    if db_manager.client is not None:
        db_manager.client.close()
        db_manager.client = None
        db_manager.db = None


def get_database() -> AsyncIOMotorDatabase:
    """Return active database handle."""
    if db_manager.db is None:
        raise RuntimeError("Database is not initialized")
    return db_manager.db


async def ensure_indexes_and_validators(db: AsyncIOMotorDatabase) -> None:
    """Create all 15 collections, apply $jsonSchema validation, and build indexes."""
    try:
        existing = set(await db.list_collection_names())
    except Exception:
        existing = set()

    for name in COLLECTIONS:
        if name not in existing:
            try:
                await db.create_collection(name)
            except Exception:
                pass

    # Apply $jsonSchema validators where supported (real MongoDB; skipped gracefully in lightweight mocks)
    for col_name, validator in COLLECTION_VALIDATORS.items():
        try:
            await db.command(
                {
                    "collMod": col_name,
                    "validator": validator,
                    "validationLevel": "moderate",
                }
            )
        except OperationFailure:
            pass
        except Exception:
            pass

    index_specs = {
        "users": [
            IndexModel([("email", ASCENDING)], unique=True, name="uniq_email"),
            IndexModel([("role", ASCENDING), ("status", ASCENDING)], name="idx_role_status"),
            IndexModel([("created_at", DESCENDING)], name="idx_users_created"),
        ],
        "refresh_tokens": [
            IndexModel([("jti", ASCENDING)], unique=True, name="uniq_jti"),
            IndexModel([("token_hash", ASCENDING)], unique=True, name="uniq_token_hash"),
            IndexModel([("user_id", ASCENDING), ("family_id", ASCENDING)], name="idx_user_family"),
            IndexModel([("expires_at", ASCENDING)], expireAfterSeconds=0, name="ttl_refresh_tokens"),
        ],
        "assessments": [
            IndexModel([("category", ASCENDING), ("is_active", ASCENDING)], name="idx_assess_cat"),
            IndexModel([("slug", ASCENDING)], unique=True, sparse=True, name="uniq_assess_slug"),
        ],
        "questions": [
            IndexModel([("content_hash", ASCENDING)], unique=True, name="uniq_question_hash"),
            IndexModel(
                [
                    ("category", ASCENDING),
                    ("subcategory", ASCENDING),
                    ("difficulty", ASCENDING),
                    ("validation_status", ASCENDING),
                    ("is_active", ASCENDING),
                ],
                name="idx_question_selection",
            ),
            IndexModel([("tags", ASCENDING)], name="idx_question_tags"),
        ],
        "examination_sessions": [
            IndexModel([("session_token", ASCENDING)], unique=True, name="uniq_session_token"),
            IndexModel([("user_id", ASCENDING), ("status", ASCENDING), ("started_at", DESCENDING)], name="idx_user_sessions"),
            IndexModel([("expires_at", ASCENDING)], name="idx_session_expiry"),
        ],
        "examination_answers": [
            IndexModel([("session_id", ASCENDING), ("question_id", ASCENDING)], unique=True, name="uniq_session_question"),
            IndexModel([("user_id", ASCENDING), ("session_id", ASCENDING)], name="idx_answer_user_session"),
        ],
        "examination_results": [
            IndexModel([("session_id", ASCENDING)], unique=True, name="uniq_result_session"),
            IndexModel([("user_id", ASCENDING), ("submitted_at", DESCENDING)], name="idx_result_user_time"),
            IndexModel([("review_status", ASCENDING)], name="idx_result_review"),
        ],
        "personality_responses": [
            IndexModel([("session_id", ASCENDING), ("item_id", ASCENDING)], unique=True, name="uniq_pers_item"),
            IndexModel([("user_id", ASCENDING), ("assessment_type", ASCENDING)], name="idx_pers_user_type"),
        ],
        "personality_profiles": [
            IndexModel([("session_id", ASCENDING)], unique=True, name="uniq_pers_profile_session"),
            IndexModel([("user_id", ASCENDING), ("assessment_type", ASCENDING), ("created_at", DESCENDING)], name="idx_pers_profiles"),
        ],
        "proctoring_sessions": [
            IndexModel([("exam_session_id", ASCENDING)], unique=True, name="uniq_proctor_exam"),
            IndexModel([("user_id", ASCENDING), ("status", ASCENDING)], name="idx_proctor_user_status"),
            IndexModel([("risk_level", ASCENDING), ("risk_score", DESCENDING)], name="idx_proctor_risk"),
        ],
        "proctoring_events": [
            IndexModel([("proctoring_session_id", ASCENDING), ("timestamp", DESCENDING)], name="idx_proctor_events_time"),
            IndexModel([("exam_session_id", ASCENDING), ("severity", ASCENDING)], name="idx_proctor_events_sev"),
            IndexModel([("ttl_expires_at", ASCENDING)], expireAfterSeconds=0, name="ttl_proctoring_events"),
        ],
        "audit_logs": [
            IndexModel([("actor_id", ASCENDING), ("created_at", DESCENDING)], name="idx_audit_actor"),
            IndexModel([("action", ASCENDING), ("created_at", DESCENDING)], name="idx_audit_action"),
        ],
        "notifications": [
            IndexModel([("user_id", ASCENDING), ("is_read", ASCENDING), ("created_at", DESCENDING)], name="idx_notif_user"),
            IndexModel([("expires_at", ASCENDING)], expireAfterSeconds=0, name="ttl_notifications"),
        ],
        "question_sources": [
            IndexModel([("source_key", ASCENDING)], unique=True, name="uniq_source_key"),
        ],
        "system_settings": [
            IndexModel([("key", ASCENDING)], unique=True, name="uniq_setting_key"),
        ],
        "shared_links": [
            IndexModel([("share_code", ASCENDING)], unique=True, name="uniq_share_code"),
            IndexModel([("created_by", ASCENDING), ("created_at", DESCENDING)], name="idx_share_creator"),
        ],
    }

    for col_name, models in index_specs.items():
        try:
            await db[col_name].create_indexes(models)
        except Exception as exc:
            logger.warning("Index creation partial warning", extra={"extra_data": {"collection": col_name, "error": str(exc)}})


async def run_in_transaction(fn: Callable[[Any], Awaitable[T]]) -> T:
    """Execute multi-document writes in a MongoDB transaction when supported, else run sequentially."""
    if db_manager.client is not None and db_manager.supports_transactions:
        async with await db_manager.client.start_session() as session:
            return await session.with_transaction(fn)
    return await fn(None)
