"""In-app notifications endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import get_current_user
from app.core.database import get_database
from app.repositories.base import oid, serialize_doc
from app.schemas.common import MessageResponse

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get("/")
async def list_notifications(user: dict = Depends(get_current_user)) -> dict:
    db = get_database()
    uid = str(user["_id"])
    docs = await db["notifications"].find({"user_id": uid}).sort("created_at", -1).limit(30).to_list(length=30)
    unread_count = await db["notifications"].count_documents({"user_id": uid, "is_read": False})
    return {"items": [serialize_doc(d) for d in docs], "unread_count": unread_count}


@router.patch("/{notification_id}/read", response_model=MessageResponse)
async def mark_read(notification_id: str, user: dict = Depends(get_current_user)) -> MessageResponse:
    db = get_database()
    res = await db["notifications"].update_one(
        {"_id": oid(notification_id, "notification_id"), "user_id": str(user["_id"])},
        {"$set": {"is_read": True}},
    )
    if res.matched_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found")
    return MessageResponse(message="Notification marked as read")


@router.post("/read-all", response_model=MessageResponse)
async def mark_all_read(user: dict = Depends(get_current_user)) -> MessageResponse:
    db = get_database()
    await db["notifications"].update_many({"user_id": str(user["_id"]), "is_read": False}, {"$set": {"is_read": True}})
    return MessageResponse(message="All notifications marked as read")
