"""API routes for creating, managing, and resolving shareable candidate exam & question links."""

from typing import List, Optional
from fastapi import APIRouter, Depends

from app.api.deps import default_rate_limit, get_current_user
from app.schemas.shares import ShareCreateRequest, SharePublicPreviewResponse, ShareRecordResponse
from app.services import share_service

router = APIRouter(prefix="/shares", tags=["Shared Links"])


@router.post("/", response_model=ShareRecordResponse, dependencies=[Depends(default_rate_limit)])
async def create_share_link(
    payload: ShareCreateRequest,
    user: dict = Depends(get_current_user),
) -> ShareRecordResponse:
    return await share_service.create_shared_link(user, payload)


@router.get("/mine", response_model=List[ShareRecordResponse])
async def get_my_share_links(user: dict = Depends(get_current_user)) -> List[ShareRecordResponse]:
    return await share_service.list_my_shared_links(user)


@router.get("/questions/picker", dependencies=[Depends(default_rate_limit)])
async def browse_questions_for_share(
    category: Optional[str] = None,
    subcategory: Optional[str] = None,
    search: Optional[str] = None,
    page: int = 1,
    page_size: int = 20,
    _: dict = Depends(get_current_user),
) -> dict:
    return await share_service.list_picker_questions(
        category=category,
        subcategory=subcategory,
        search=search,
        page=page,
        page_size=page_size,
    )


@router.get("/{share_code}", response_model=SharePublicPreviewResponse, dependencies=[Depends(default_rate_limit)])
async def resolve_share_link(share_code: str) -> SharePublicPreviewResponse:
    return await share_service.get_public_share_preview(share_code)


@router.delete("/{share_code}", dependencies=[Depends(default_rate_limit)])
async def revoke_share_link(share_code: str, user: dict = Depends(get_current_user)) -> dict:
    return await share_service.revoke_shared_link(share_code, user)
