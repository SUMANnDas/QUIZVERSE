"""User analytics dashboard API."""

from fastapi import APIRouter, Depends

from app.api.deps import get_current_user
from app.services.analytics_service import get_user_dashboard_analytics

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/dashboard")
async def user_dashboard(user: dict = Depends(get_current_user)) -> dict:
    return await get_user_dashboard_analytics(str(user["_id"]))
