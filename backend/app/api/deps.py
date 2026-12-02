"""FastAPI dependencies for authentication, RBAC, CSRF verification, and rate limiting."""

import hmac
from typing import Any, Dict
from bson import ObjectId
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import get_settings
from app.core.database import get_database
from app.core.logging import user_id_ctx
from app.middleware.security import client_ip, rate_limiter
from app.security.jwt_tokens import TokenValidationError, decode_access_token, verify_csrf_token

bearer_scheme = HTTPBearer(auto_error=False)


async def default_rate_limit(request: Request) -> None:
    settings = get_settings()
    await rate_limiter.check(
        key=client_ip(request),
        bucket="api_default",
        limit=settings.RATE_LIMIT_DEFAULT,
        window_seconds=settings.RATE_LIMIT_WINDOW_SECONDS,
    )


async def auth_rate_limit(request: Request) -> None:
    settings = get_settings()
    await rate_limiter.check(
        key=client_ip(request),
        bucket="api_auth",
        limit=settings.RATE_LIMIT_AUTH,
        window_seconds=settings.RATE_LIMIT_WINDOW_SECONDS,
    )


async def proctor_rate_limit(request: Request) -> None:
    settings = get_settings()
    await rate_limiter.check(
        key=client_ip(request),
        bucket="api_proctor",
        limit=max(settings.RATE_LIMIT_DEFAULT, 240),
        window_seconds=settings.RATE_LIMIT_WINDOW_SECONDS,
    )


async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> Dict[str, Any]:
    token = credentials.credentials if credentials else request.cookies.get("qv_access_token")
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        claims = decode_access_token(token)
    except TokenValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    db = get_database()
    if not ObjectId.is_valid(claims["sub"]):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid user identifier")

    user = await db["users"].find_one({"_id": ObjectId(claims["sub"])})
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User account no longer exists")
    if user.get("status") == "suspended":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account suspended")

    user_id_ctx.set(str(user["_id"]))
    return user


async def require_admin(user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    if user.get("role") != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Administrator privileges required")
    return user


def enforce_cookie_csrf(request: Request) -> None:
    """Validate double-submit cookie & HMAC CSRF header when authenticating via browser cookies."""
    if request.cookies.get("qv_refresh_token") or (
        not request.headers.get("Authorization") and request.cookies.get("qv_access_token")
    ):
        csrf_hdr = request.headers.get("X-CSRF-Token", "")
        csrf_cookie = request.cookies.get("qv_csrf_token", "")
        if (
            not csrf_hdr
            or not csrf_cookie
            or not hmac.compare_digest(csrf_hdr, csrf_cookie)
            or not verify_csrf_token(csrf_hdr)
        ):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Missing or invalid CSRF token")
