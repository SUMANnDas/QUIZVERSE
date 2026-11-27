"""Immutable audit log service and in-app notification dispatcher."""

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional
from bson import ObjectId

from app.core.database import get_database


async def record_audit_log(
    actor_id: str,
    actor_email: str,
    action: str,
    target_type: str,
    target_id: str,
    details: Optional[Dict[str, Any]] = None,
    ip_address: Optional[str] = None,
) -> None:
    """Append an immutable administrative/security audit record."""
    db = get_database()
    await db["audit_logs"].insert_one(
        {
            "actor_id": actor_id,
            "actor_email": actor_email,
            "action": action,
            "target_type": target_type,
            "target_id": target_id,
            "details": details or {},
            "ip_address": ip_address,
            "created_at": datetime.now(timezone.utc),
        }
    )


async def create_notification(
    user_id: str | ObjectId,
    title: str,
    message: str,
    category: str = "system",
    link: Optional[str] = None,
    ttl_days: int = 30,
) -> str:
    """Create an in-app notification for a user."""
    db = get_database()
    now = datetime.now(timezone.utc)
    doc = {
        "user_id": str(user_id),
        "title": title,
        "message": message,
        "category": category,
        "link": link,
        "is_read": False,
        "created_at": now,
        "expires_at": now + timedelta(days=ttl_days),
    }
    res = await db["notifications"].insert_one(doc)
    return str(res.inserted_id)
