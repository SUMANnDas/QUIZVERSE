"""JWT access & refresh token issuance, verification, and CSRF protection."""

from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import secrets
from typing import Any, Dict, Tuple
import uuid
import jwt
from jwt import InvalidTokenError

from app.core.config import get_settings


class TokenValidationError(Exception):
    """Raised when a JWT fails signature, expiry, or claim validation."""


def create_access_token(user_id: str, email: str, role: str) -> Tuple[str, str, datetime]:
    """Create a short-lived signed JWT access token."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    jti = str(uuid.uuid4())
    payload: Dict[str, Any] = {
        "sub": user_id,
        "email": email,
        "role": role,
        "type": "access",
        "jti": jti,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    token = jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    return token, jti, expires_at


def create_refresh_token(user_id: str, family_id: str | None = None) -> Tuple[str, str, str, datetime]:
    """Create a rotatable signed JWT refresh token bound to a token family."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    jti = str(uuid.uuid4())
    fid = family_id or str(uuid.uuid4())
    payload: Dict[str, Any] = {
        "sub": user_id,
        "family_id": fid,
        "type": "refresh",
        "jti": jti,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    token = jwt.encode(payload, settings.JWT_REFRESH_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    return token, jti, fid, expires_at


def decode_access_token(token: str) -> Dict[str, Any]:
    """Validate and decode an access token."""
    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
    except InvalidTokenError as exc:
        raise TokenValidationError("Invalid or expired access token") from exc
    if payload.get("type") != "access" or not payload.get("sub") or not payload.get("role"):
        raise TokenValidationError("Malformed access token claims")
    return payload


def decode_refresh_token(token: str) -> Dict[str, Any]:
    """Validate and decode a refresh token."""
    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.JWT_REFRESH_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
    except InvalidTokenError as exc:
        raise TokenValidationError("Invalid or expired refresh token") from exc
    if payload.get("type") != "refresh" or not payload.get("sub") or not payload.get("family_id"):
        raise TokenValidationError("Malformed refresh token claims")
    return payload


def generate_csrf_token() -> str:
    """Create an HMAC-signed CSRF token for cookie-backed auth flows."""
    settings = get_settings()
    nonce = secrets.token_urlsafe(24)
    sig = hmac.new(
        settings.CSRF_SECRET_KEY.encode("utf-8"),
        nonce.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return f"{nonce}.{sig}"


def verify_csrf_token(token: str) -> bool:
    """Verify an HMAC-signed CSRF token."""
    if not token or "." not in token:
        return False
    nonce, sig = token.split(".", 1)
    settings = get_settings()
    expected = hmac.new(
        settings.CSRF_SECRET_KEY.encode("utf-8"),
        nonce.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(sig, expected)
