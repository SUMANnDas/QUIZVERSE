"""Authentication, registration, verification, password reset, and session endpoints."""

from typing import List, Optional
from fastapi import APIRouter, Body, Depends, HTTPException, Query, Request, Response, status

from app.api.deps import auth_rate_limit, enforce_cookie_csrf, get_current_user
from app.core.config import get_settings
from app.middleware.security import client_ip
from app.security.jwt_tokens import create_ws_ticket
from app.schemas.auth import (
    AuthTokenResponse,
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
    LogoutRequest,
    ProfileUpdateRequest,
    RefreshRequest,
    RegisterRequest,
    RegisterResponse,
    ResendVerificationRequest,
    ResetPasswordRequest,
    SessionRecordResponse,
    UserPublicResponse,
    VerifyEmailRequest,
)
from app.schemas.common import MessageResponse
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _set_refresh_cookie(response: Response, refresh_token: str, csrf_token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key="qv_refresh_token",
        value=refresh_token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        path="/api/v1/auth",
    )
    response.set_cookie(
        key="qv_csrf_token",
        value=csrf_token,
        httponly=False,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        path="/",
    )


@router.post("/register", response_model=RegisterResponse, status_code=status.HTTP_201_CREATED, dependencies=[Depends(auth_rate_limit)])
async def register(payload: RegisterRequest, request: Request) -> RegisterResponse:
    return await auth_service.register_user(payload, ip_address=client_ip(request))


@router.post("/verify-email", response_model=MessageResponse, dependencies=[Depends(auth_rate_limit)])
async def verify_email(payload: VerifyEmailRequest) -> MessageResponse:
    res = await auth_service.verify_user_email(payload.token)
    return MessageResponse(**res)


@router.post("/resend-verification", dependencies=[Depends(auth_rate_limit)])
async def resend_verification(payload: ResendVerificationRequest) -> dict:
    return await auth_service.resend_verification_email(payload.email)


@router.post("/login", response_model=AuthTokenResponse, dependencies=[Depends(auth_rate_limit)])
async def login(payload: LoginRequest, request: Request, response: Response) -> AuthTokenResponse:
    res = await auth_service.authenticate_user(
        payload,
        user_agent=request.headers.get("user-agent"),
        ip_address=client_ip(request),
    )
    _set_refresh_cookie(response, res.refresh_token, res.csrf_token)
    return res


@router.post("/refresh", response_model=AuthTokenResponse, dependencies=[Depends(auth_rate_limit)])
async def refresh_tokens(
    request: Request,
    response: Response,
    payload: RefreshRequest = Body(default_factory=RefreshRequest),
) -> AuthTokenResponse:
    cookie_token = request.cookies.get("qv_refresh_token")
    if cookie_token and not payload.refresh_token:
        enforce_cookie_csrf(request)
        raw_token = cookie_token
    elif payload.refresh_token:
        raw_token = payload.refresh_token
    else:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token missing")

    res = await auth_service.rotate_refresh_token(
        raw_token,
        user_agent=request.headers.get("user-agent"),
        ip_address=client_ip(request),
    )
    _set_refresh_cookie(response, res.refresh_token, res.csrf_token)
    return res


@router.post("/logout", response_model=MessageResponse)
async def logout(
    request: Request,
    response: Response,
    payload: LogoutRequest = Body(default_factory=LogoutRequest),
    user: dict = Depends(get_current_user),
) -> MessageResponse:
    settings = get_settings()
    raw_token = payload.refresh_token or request.cookies.get("qv_refresh_token")
    await auth_service.logout_user(str(user["_id"]), raw_refresh_token=raw_token, all_sessions=payload.all_sessions)
    response.delete_cookie("qv_refresh_token", path="/api/v1/auth", secure=settings.COOKIE_SECURE, samesite=settings.COOKIE_SAMESITE)
    response.delete_cookie("qv_csrf_token", path="/", secure=settings.COOKIE_SECURE, samesite=settings.COOKIE_SAMESITE)
    return MessageResponse(message="Logged out successfully")


@router.post("/ws-ticket")
async def issue_ws_ticket(
    purpose: str = Query(default="admin_proctoring"),
    target_id: str = Query(default=""),
    user: dict = Depends(get_current_user),
) -> dict:
    if purpose == "admin_proctoring" and user.get("role") != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Administrator role required")
    if purpose not in {"admin_proctoring", "session_proctoring"}:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported WebSocket ticket purpose")
    return {"ticket": create_ws_ticket(str(user["_id"]), user.get("role", "user"), purpose, target_id)}


@router.post("/forgot-password", dependencies=[Depends(auth_rate_limit)])
async def forgot_password(payload: ForgotPasswordRequest) -> dict:
    return await auth_service.request_password_reset(payload.email)


@router.post("/reset-password", response_model=MessageResponse, dependencies=[Depends(auth_rate_limit)])
async def reset_password(payload: ResetPasswordRequest) -> MessageResponse:
    res = await auth_service.reset_password(payload)
    return MessageResponse(**res)


@router.get("/me", response_model=UserPublicResponse)
async def get_me(user: dict = Depends(get_current_user)) -> UserPublicResponse:
    return auth_service._to_user_public(user)


@router.put("/me", response_model=UserPublicResponse)
async def update_me(payload: ProfileUpdateRequest, user: dict = Depends(get_current_user)) -> UserPublicResponse:
    return await auth_service.update_user_profile(user, payload)


@router.post("/change-password", response_model=MessageResponse, dependencies=[Depends(auth_rate_limit)])
async def change_password(payload: ChangePasswordRequest, user: dict = Depends(get_current_user)) -> MessageResponse:
    res = await auth_service.change_user_password(user, payload)
    return MessageResponse(**res)


@router.get("/sessions", response_model=List[SessionRecordResponse])
async def get_sessions(user: dict = Depends(get_current_user)) -> list:
    return await auth_service.list_user_sessions(str(user["_id"]))


@router.delete("/sessions/{jti}", response_model=MessageResponse)
async def revoke_session(jti: str, user: dict = Depends(get_current_user)) -> MessageResponse:
    res = await auth_service.revoke_session_by_jti(str(user["_id"]), jti)
    return MessageResponse(**res)
