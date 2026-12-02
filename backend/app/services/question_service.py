"""Question CRUD, validation, duplicate detection, dataset import, and hybrid acquisition service."""

from abc import ABC, abstractmethod
import csv
from datetime import datetime, timezone
import hashlib
import html
import io
import json
from pathlib import Path
import re
from typing import Any, Dict, List, Optional
import httpx
from bson import ObjectId
from fastapi import HTTPException, status

from app.core.config import get_settings
from app.core.database import get_database
from app.core.logging import get_logger
from app.repositories.base import oid, paginate_collection, serialize_doc
from app.schemas.common import GK_SUBCATEGORIES, IQ_SUBCATEGORIES
from app.schemas.question import ExternalSyncRequest, QuestionCreate, QuestionImportResult, QuestionUpdate
from app.security.sanitizer import escape_regex_query, sanitize_text

logger = get_logger("quizverse.questions")


def compute_content_hash(statement: str, subcategory: str, question_type: str) -> str:
    """Compute canonical normalized SHA-256 hash to prevent duplicate questions."""
    norm_stmt = re.sub(r"\s+", " ", statement.strip().lower())
    norm_sub = subcategory.strip().lower()
    norm_type = question_type.strip().lower()
    raw = f"{norm_type}::{norm_sub}::{norm_stmt}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def validate_question_consistency(q: QuestionCreate) -> None:
    """Validate answer key structure against question type and options."""
    if q.question_type in {"single_choice", "image_based", "logical_puzzle"}:
        if q.options:
            opt_ids = {opt.id for opt in q.options}
            if str(q.correct_answer) not in opt_ids:
                raise ValueError(f"correct_answer '{q.correct_answer}' does not match any option id")
    elif q.question_type == "multiple_select":
        if len(q.options) < 2:
            raise ValueError("multiple_select questions require at least 2 options")
        opt_ids = {opt.id for opt in q.options}
        if not isinstance(q.correct_answer, list) or not q.correct_answer:
            raise ValueError("multiple_select correct_answer must be a non-empty list of option ids")
        if not set(map(str, q.correct_answer)).issubset(opt_ids):
            raise ValueError("All multiple_select correct_answer ids must exist in options")
    elif q.question_type == "true_false":
        if str(q.correct_answer).lower() not in {"true", "false"}:
            raise ValueError("true_false correct_answer must be 'true' or 'false'")
    elif q.question_type == "numerical":
        try:
            float(q.correct_answer)
        except (TypeError, ValueError) as exc:
            raise ValueError("numerical correct_answer must be numeric") from exc


def _normalize_question_doc(q: QuestionCreate, is_seed: bool = False) -> Dict[str, Any]:
    validate_question_consistency(q)
    now = datetime.now(timezone.utc)
    options_list = [opt.model_dump() for opt in q.options]
    if q.question_type == "true_false" and not options_list:
        options_list = [{"id": "true", "text": "True"}, {"id": "false", "text": "False"}]

    return {
        "statement": sanitize_text(q.statement, max_length=3000),
        "category": q.category,
        "subcategory": sanitize_text(q.subcategory, max_length=100),
        "difficulty": q.difficulty.strip().lower(),
        "question_type": q.question_type,
        "options": options_list,
        "correct_answer": q.correct_answer,
        "numerical_tolerance": q.numerical_tolerance,
        "explanation": sanitize_text(q.explanation, max_length=3000),
        "tags": [sanitize_text(t, max_length=40).lower() for t in q.tags if t.strip()],
        "time_recommendation_sec": q.time_recommendation_sec,
        "source": sanitize_text(q.source, max_length=200),
        "image_data_url": q.image_data_url,
        "validation_status": q.validation_status,
        "is_seed": is_seed,
        "is_active": True,
        "content_hash": compute_content_hash(q.statement, q.subcategory, q.question_type),
        "created_at": now,
        "updated_at": now,
    }


async def create_question(payload: QuestionCreate, is_seed: bool = False) -> Dict[str, Any]:
    db = get_database()
    try:
        doc = _normalize_question_doc(payload, is_seed=is_seed)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    existing = await db["questions"].find_one({"content_hash": doc["content_hash"]})
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A duplicate question already exists")

    res = await db["questions"].insert_one(doc)
    created = await db["questions"].find_one({"_id": res.inserted_id})
    return serialize_doc(created)


async def list_questions_admin(
    category: Optional[str] = None,
    subcategory: Optional[str] = None,
    difficulty: Optional[str] = None,
    question_type: Optional[str] = None,
    validation_status: Optional[str] = None,
    search: Optional[str] = None,
    page: int = 1,
    page_size: int = 20,
) -> Dict[str, Any]:
    db = get_database()
    query: Dict[str, Any] = {}
    if category:
        query["category"] = category
    if subcategory:
        query["subcategory"] = subcategory
    if difficulty:
        query["difficulty"] = difficulty.lower()
    if question_type:
        query["question_type"] = question_type
    if validation_status:
        query["validation_status"] = validation_status
    if search:
        query["statement"] = {"$regex": escape_regex_query(search), "$options": "i"}
    return await paginate_collection(db["questions"], query, page=page, page_size=page_size, sort=[("created_at", -1)])


async def update_question(question_id: str, payload: QuestionUpdate) -> Dict[str, Any]:
    db = get_database()
    q_oid = oid(question_id, "question_id")
    existing = await db["questions"].find_one({"_id": q_oid})
    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Question not found")

    updates = payload.model_dump(exclude_none=True)
    if "statement" in updates:
        updates["statement"] = sanitize_text(updates["statement"], max_length=3000)
    if "subcategory" in updates:
        updates["subcategory"] = sanitize_text(updates["subcategory"], max_length=100)
    if "source" in updates:
        updates["source"] = sanitize_text(updates["source"], max_length=200)
    if "tags" in updates:
        updates["tags"] = [sanitize_text(t, max_length=40).lower() for t in updates["tags"] if isinstance(t, str) and t.strip()]
    if "explanation" in updates:
        updates["explanation"] = sanitize_text(updates["explanation"], max_length=3000)
    if "difficulty" in updates:
        updates["difficulty"] = updates["difficulty"].strip().lower()
    if "options" in updates:
        updates["options"] = [opt.model_dump() if hasattr(opt, "model_dump") else opt for opt in updates["options"]]
    updates["updated_at"] = datetime.now(timezone.utc)

    # Recompute content_hash and re-validate consistency on merged document
    merged = {**existing, **updates}
    try:
        q_check = QuestionCreate(
            statement=merged["statement"],
            category=merged["category"],
            subcategory=merged["subcategory"],
            difficulty=merged["difficulty"],
            question_type=merged["question_type"],
            options=merged.get("options", []),
            correct_answer=merged["correct_answer"],
            numerical_tolerance=merged.get("numerical_tolerance", 0.01),
            explanation=merged["explanation"],
            tags=merged.get("tags", []),
            time_recommendation_sec=merged.get("time_recommendation_sec", 60),
            source=merged.get("source", "admin_manual"),
            image_data_url=merged.get("image_data_url"),
            validation_status=merged.get("validation_status", "verified"),
        )
        validate_question_consistency(q_check)
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    stmt = updates.get("statement", existing["statement"])
    sub = updates.get("subcategory", existing["subcategory"])
    qtype = updates.get("question_type", existing["question_type"])
    updates["content_hash"] = compute_content_hash(stmt, sub, qtype)

    dup = await db["questions"].find_one({"content_hash": updates["content_hash"], "_id": {"$ne": q_oid}})
    if dup:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A duplicate question with this content already exists")

    await db["questions"].update_one({"_id": q_oid}, {"$set": updates})
    updated = await db["questions"].find_one({"_id": q_oid})
    return serialize_doc(updated)


async def delete_question(question_id: str) -> Dict[str, str]:
    db = get_database()
    q_oid = oid(question_id, "question_id")
    res = await db["questions"].delete_one({"_id": q_oid})
    if res.deleted_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Question not found")
    return {"message": "Question deleted"}


async def import_question_records(records: List[Dict[str, Any]], source_label: str = "dataset_import", is_seed: bool = False) -> QuestionImportResult:
    """Validate, deduplicate, and bulk import question dictionaries."""
    db = get_database()
    imported = 0
    duplicates = 0
    rejected = 0
    errors: List[Dict[str, Any]] = []

    seen_hashes = set()
    staged_docs: List[Dict[str, Any]] = []

    for idx, raw in enumerate(records):
        try:
            q_model = QuestionCreate(**{**raw, "source": raw.get("source") or source_label})
            doc = _normalize_question_doc(q_model, is_seed=is_seed)
            chash = doc["content_hash"]
            if chash in seen_hashes:
                duplicates += 1
                continue
            seen_hashes.add(chash)
            staged_docs.append(doc)
        except Exception as exc:
            rejected += 1
            errors.append({"row": idx + 1, "error": str(exc)})

    docs_to_insert: List[Dict[str, Any]] = []
    if staged_docs:
        candidate_hashes = [d["content_hash"] for d in staged_docs]
        existing_cursor = db["questions"].find({"content_hash": {"$in": candidate_hashes}}, {"content_hash": 1})
        existing_hashes = {d["content_hash"] async for d in existing_cursor}
        for doc in staged_docs:
            if doc["content_hash"] in existing_hashes:
                duplicates += 1
            else:
                docs_to_insert.append(doc)

    if docs_to_insert:
        await db["questions"].insert_many(docs_to_insert, ordered=False)
        imported = len(docs_to_insert)

    return QuestionImportResult(
        imported_count=imported,
        duplicate_count=duplicates,
        rejected_count=rejected,
        errors=errors[:25],
    )


def parse_csv_questions(csv_text: str) -> List[Dict[str, Any]]:
    """Parse CSV upload into QuestionCreate-compatible records."""
    reader = csv.DictReader(io.StringIO(csv_text))
    records: List[Dict[str, Any]] = []
    for row in reader:
        options = []
        for opt_key in ("option_a", "option_b", "option_c", "option_d"):
            val = (row.get(opt_key) or "").strip()
            if val:
                opt_id = opt_key.split("_")[1]
                options.append({"id": opt_id, "text": val})
        raw_ans = (row.get("correct_answer") or "").strip()
        qtype = (row.get("question_type") or "single_choice").strip()
        ans: Any = raw_ans
        if qtype == "multiple_select":
            ans = [a.strip() for a in raw_ans.split("|") if a.strip()]
        elif qtype == "numerical":
            try:
                ans = float(raw_ans)
            except ValueError:
                pass
        tags = [t.strip() for t in (row.get("tags") or "").split(",") if t.strip()]
        try:
            time_rec = max(10, min(900, int((row.get("time_recommendation_sec") or "60").strip())))
        except ValueError:
            time_rec = 60
        records.append(
            {
                "statement": row.get("statement", ""),
                "category": row.get("category", "general_knowledge"),
                "subcategory": row.get("subcategory", "World General Knowledge"),
                "difficulty": row.get("difficulty", "medium"),
                "question_type": qtype,
                "options": options,
                "correct_answer": ans,
                "explanation": row.get("explanation") or "Validated imported question.",
                "tags": tags,
                "time_recommendation_sec": time_rec,
                "source": row.get("source") or "csv_import",
                "validation_status": row.get("validation_status") or "pending_review",
            }
        )
    return records


class QuestionSourceProvider(ABC):
    """Abstraction over trusted APIs, open curated datasets, and optional AI generation."""

    source_key: str

    @abstractmethod
    async def fetch(self, req: ExternalSyncRequest) -> List[Dict[str, Any]]:
        raise NotImplementedError


class OpenTDBProvider(QuestionSourceProvider):
    """Fetches public verified trivia questions from OpenTDB with safe category mapping."""

    source_key = "opentdb"

    SUBCATEGORY_MAP = {
        "Science": 17,
        "Computer Science": 18,
        "History": 23,
        "Geography": 22,
        "Sports": 21,
        "Art and Culture": 25,
        "Politics and Economy": 24,
        "World General Knowledge": 9,
    }

    async def fetch(self, req: ExternalSyncRequest) -> List[Dict[str, Any]]:
        settings = get_settings()
        if not settings.OPENTDB_ENABLED:
            return []
        params: Dict[str, Any] = {"amount": min(req.amount, 25), "type": "multiple"}
        if req.difficulty in {"easy", "medium", "hard"}:
            params["difficulty"] = req.difficulty
        if req.subcategory and req.subcategory in self.SUBCATEGORY_MAP:
            params["category"] = self.SUBCATEGORY_MAP[req.subcategory]

        try:
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.get("https://opentdb.com/api.php", params=params)
                resp.raise_for_status()
                payload = resp.json()
        except Exception as exc:
            logger.warning("OpenTDB fetch unavailable; falling back cleanly", extra={"extra_data": {"error": str(exc)}})
            return []

        if payload.get("response_code") != 0:
            return []

        results: List[Dict[str, Any]] = []
        for item in payload.get("results", []):
            stmt = html.unescape(item.get("question", ""))
            correct_text = html.unescape(item.get("correct_answer", ""))
            incorrect = [html.unescape(x) for x in item.get("incorrect_answers", [])]
            all_texts = incorrect + [correct_text]
            options = [{"id": chr(97 + idx), "text": txt} for idx, txt in enumerate(all_texts)]
            correct_id = chr(97 + len(incorrect))
            sub = req.subcategory or "World General Knowledge"
            if sub not in GK_SUBCATEGORIES:
                sub = "World General Knowledge"
            results.append(
                {
                    "statement": stmt,
                    "category": "general_knowledge",
                    "subcategory": sub,
                    "difficulty": item.get("difficulty", "medium"),
                    "question_type": "single_choice",
                    "options": options,
                    "correct_answer": correct_id,
                    "explanation": f"Verified answer from OpenTDB reference dataset: {correct_text}.",
                    "tags": ["opentdb", sub.lower().replace(" ", "-")],
                    "time_recommendation_sec": 45,
                    "source": "opentdb_api",
                    "validation_status": "verified",
                }
            )
        return results


class CuratedDatasetProvider(QuestionSourceProvider):
    """Loads curated JSON dataset files from datasets/processed/."""

    source_key = "curated_dataset"

    async def fetch(self, req: ExternalSyncRequest) -> List[Dict[str, Any]]:
        dataset_path = Path(__file__).resolve().parents[3] / "datasets" / "processed" / "gk_iq_seed.json"
        if not dataset_path.exists():
            return []
        data = json.loads(dataset_path.read_text(encoding="utf-8"))
        filtered = [
            item
            for item in data
            if (not req.category or item.get("category") == req.category)
            and (not req.subcategory or item.get("subcategory") == req.subcategory)
            and (not req.difficulty or item.get("difficulty") == req.difficulty)
        ]
        return filtered[: req.amount]


class AIExtensionProvider(QuestionSourceProvider):
    """Optional AI-assisted generator; strictly forces pending_review until human validation."""

    source_key = "ai_extension"

    async def fetch(self, req: ExternalSyncRequest) -> List[Dict[str, Any]]:
        settings = get_settings()
        if not settings.AI_QUESTION_GEN_ENABLED or not settings.AI_PROVIDER_API_KEY or not settings.AI_PROVIDER_BASE_URL:
            return []
        # Any externally generated draft MUST be placed in pending_review
        prompt = (
            f"Generate {min(req.amount, 5)} original {req.difficulty or 'medium'} assessment questions "
            f"for {req.category} / {req.subcategory or 'General'}. Return JSON array."
        )
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(
                    settings.AI_PROVIDER_BASE_URL,
                    headers={"Authorization": f"Bearer {settings.AI_PROVIDER_API_KEY}"},
                    json={"prompt": prompt},
                )
                resp.raise_for_status()
                items = resp.json().get("questions", [])
                for item in items:
                    item["validation_status"] = "pending_review"
                    item["source"] = "ai_generated_unverified"
                return items
        except Exception as exc:
            logger.warning("Optional AI provider failed cleanly", extra={"extra_data": {"error": str(exc)}})
            return []


async def sync_external_questions(req: ExternalSyncRequest) -> QuestionImportResult:
    """Acquire questions via priority providers, cache source stats, validate & deduplicate."""
    providers: Dict[str, QuestionSourceProvider] = {
        "opentdb": OpenTDBProvider(),
        "curated_dataset": CuratedDatasetProvider(),
        "ai_extension": AIExtensionProvider(),
    }
    provider = providers[req.provider]
    records = await provider.fetch(req)
    if not records and req.provider == "opentdb":
        # Automatic fallback to local curated open dataset if external API is offline
        records = await providers["curated_dataset"].fetch(req)
        source_used = "curated_dataset_fallback"
    else:
        source_used = req.provider

    result = await import_question_records(records, source_label=source_used, is_seed=(source_used != "opentdb"))

    db = get_database()
    await db["question_sources"].update_one(
        {"source_key": source_used},
        {
            "$set": {
                "source_key": source_used,
                "last_synced_at": datetime.now(timezone.utc),
                "last_imported": result.imported_count,
                "last_duplicates": result.duplicate_count,
            }
        },
        upsert=True,
    )
    return result


async def get_catalog_metadata() -> Dict[str, Any]:
    db = get_database()
    settings_doc = await db["system_settings"].find_one({"key": "global"}) or {}
    custom_levels = settings_doc.get("custom_difficulty_levels", [])
    return {
        "general_knowledge_subcategories": GK_SUBCATEGORIES,
        "iq_reasoning_subcategories": IQ_SUBCATEGORIES,
        "difficulty_levels": ["easy", "medium", "hard", *[d for d in custom_levels if d not in {"easy", "medium", "hard"}]],
    }
