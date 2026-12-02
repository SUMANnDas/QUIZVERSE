"""Authentication, token rotation, account lockout, verification, and session management service."""

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple
from bson import ObjectId
from fastapi import HTTPException, status

from app.core.config import get_settings
from app.core.database import get_database
from app.repositories.base import serialize_doc
from app.schemas.auth import (
    AuthTokenResponse,
    ChangePasswordRequest,
    LoginRequest,
    ProfileUpdateRequest,
    RegisterRequest,
    RegisterResponse,
    ResetPasswordRequest,
    UserPublicResponse,
)
from app.security.hashing import (
    generate_opaque_token,
    hash_password,
    hash_token,
    needs_rehash,
    verify_password,
)
from app.security.jwt_tokens import (
    TokenValidationError,
    create_access_token,
    create_refresh_token,
    decode_refresh_token,
    generate_csrf_token,
)
from app.security.sanitizer import sanitize_text
from app.services.audit_service import create_notification, record_audit_log
from app.services.email_service import email_service


def _to_user_public(doc: Dict[str, Any]) -> UserPublicResponse:
    return UserPublicResponse(
        id=str(doc["_id"]),
        full_name=doc["full_name"],
        email=doc["email"],
        role=doc["role"],
        status=doc["status"],
        email_verified=bool(doc.get("email_verified", False)),
        bio=doc.get("bio"),
        organization=doc.get("organization"),
        preferred_difficulty=doc.get("preferred_difficulty", "medium"),
        created_at=doc["created_at"],
        last_login_at=doc.get("last_login_at"),
    )


async def register_user(payload: RegisterRequest, ip_address: Optional[str] = None) -> RegisterResponse:
    db = get_database()
    settings = get_settings()
    email = payload.email.strip().lower()
    full_name = sanitize_text(payload.full_name, max_length=100)

    existing = await db["users"].find_one({"email": email})
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account with this email already exists")

    now = datetime.now(timezone.utc)
    raw_verify_token = generate_opaque_token(32)
    requires_verif = settings.REQUIRE_EMAIL_VERIFICATION

    user_doc = {
        "full_name": full_name,
        "email": email,
        "password_hash": hash_password(payload.password),
        "role": "user",
        "status": "pending_verification" if requires_verif else "active",
        "email_verified": not requires_verif,
        "verification_token_hash": hash_token(raw_verify_token) if requires_verif else None,
        "verification_expires_at": (now + timedelta(hours=24)) if requires_verif else None,
        "password_reset_token_hash": None,
        "password_reset_expires_at": None,
        "failed_login_attempts": 0,
        "locked_until": None,
        "bio": None,
        "organization": None,
        "preferred_difficulty": "medium",
        "created_at": now,
        "updated_at": now,
        "last_login_at": None,
    }
    res = await db["users"].insert_one(user_doc)
    user_id = str(res.inserted_id)

    email_sent_ok = True
    if requires_verif:
        import html as html_lib
        safe_name = html_lib.escape(full_name)
        safe_url = html_lib.escape(verify_url := f"{settings.FRONTEND_URL}/verify-email?token={raw_verify_token}", quote=True)
        body_html = (
            f"<div style='font-family:Inter,Arial,sans-serif;max-width:560px;margin:0 auto;padding:24px;border:1px solid #e2e8f0;border-radius:12px;'>"
            f"<h2 style='color:#0f172a;margin:0 0 12px;'>Verify your QUIZVERSE email</h2>"
            f"<p style='color:#334155;font-size:14px;line-height:1.6;'>Hello {safe_name},</p>"
            f"<p style='color:#334155;font-size:14px;line-height:1.6;'>Click the button below to verify your email address and activate your QUIZVERSE account (valid for 24 hours):</p>"
            f"<p style='margin:24px 0;'><a href='{safe_url}' style='background:#1d4ed8;color:#ffffff;padding:12px 20px;border-radius:8px;text-decoration:none;font-weight:600;font-size:14px;'>Verify Email Address</a></p>"
            f"<p style='color:#64748b;font-size:12px;'>Or copy this link: {safe_url}</p>"
            f"<p style='color:#64748b;font-size:12px;'>Verification token: <code>{raw_verify_token}</code></p>"
            f"</div>"
        )
        email_sent_ok = await email_service.send_email(
            to_email=email,
            subject="Verify your QUIZVERSE account",
            body_text=(
                f"Hello {full_name},\n\n"
                f"Welcome to QUIZVERSE. Verify your email address using the link below (valid for 24 hours):\n"
                f"{verify_url}\n\n"
                f"Verification token: {raw_verify_token}\n"
            ),
            body_html=body_html,
            metadata={"type": "email_verification", "token": raw_verify_token},
        )

    await create_notification(
        user_id=user_id,
        title="Welcome to QUIZVERSE",
        message="Your account has been created. Explore General Knowledge, IQ, or Personality assessments.",
        category="welcome",
        link="/assessments",
    )
    await record_audit_log(
        actor_id=user_id,
        actor_email=email,
        action="user_registered",
        target_type="user",
        target_id=user_id,
        details={"requires_verification": requires_verif},
        ip_address=ip_address,
    )

    expose_dev_token = (
        requires_verif
        and settings.APP_ENV.lower() in {"development", "test"}
        and (settings.EMAIL_TRANSPORT == "local_outbox" or not email_sent_ok)
    )
    msg = (
        "Registration successful. Please verify your email address before signing in."
        if requires_verif and email_sent_ok
        else "Registration successful, though SMTP delivery failed; use the local verification fallback or check SMTP credentials."
        if requires_verif
        else "Registration successful."
    )
    return RegisterResponse(
        message=msg,
        email=email,
        requires_verification=requires_verif,
        dev_verification_token=raw_verify_token if expose_dev_token else None,
    )


async def verify_user_email(raw_token: str) -> Dict[str, str]:
    db = get_database()
    token_digest = hash_token(raw_token.strip())
    now = datetime.now(timezone.utc)
    user = await db["users"].find_one({"verification_token_hash": token_digest})
    if not user:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or already used verification token")

    expires_at = user.get("verification_expires_at")
    if expires_at and expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at and expires_at < now:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Verification token has expired")

    await db["users"].update_one(
        {"_id": user["_id"]},
        {
            "$set": {
                "email_verified": True,
                "status": "active" if user.get("status") == "pending_verification" else user.get("status", "active"),
                "verification_token_hash": None,
                "verification_expires_at": None,
                "updated_at": now,
            }
        },
    )
    await record_audit_log(
        actor_id=str(user["_id"]),
        actor_email=user["email"],
        action="email_verified",
        target_type="user",
        target_id=str(user["_id"]),
    )
    return {"message": "Email verified successfully. You may now sign in."}


async def resend_verification_email(email_raw: str) -> Dict[str, Any]:
    db = get_database()
    settings = get_settings()
    email = email_raw.strip().lower()
    user = await db["users"].find_one({"email": email})
    if not user or user.get("email_verified"):
        return {"message": "If an unverified account exists for that email, a new verification link has been sent."}

    now = datetime.now(timezone.utc)
    raw_token = generate_opaque_token(32)
    await db["users"].update_one(
        {"_id": user["_id"]},
        {
            "$set": {
                "verification_token_hash": hash_token(raw_token),
                "verification_expires_at": now + timedelta(hours=24),
                "updated_at": now,
            }
        },
    )
    verify_url = f"{settings.FRONTEND_URL}/verify-email?token={raw_token}"
    body_html = (
        f"<div style='font-family:Inter,Arial,sans-serif;max-width:560px;margin:0 auto;padding:24px;border:1px solid #e2e8f0;border-radius:12px;'>"
        f"<h2 style='color:#0f172a;margin:0 0 12px;'>QUIZVERSE Email Verification</h2>"
        f"<p style='color:#334155;font-size:14px;'>Use the button below to verify your email address:</p>"
        f"<p style='margin:24px 0;'><a href='{verify_url}' style='background:#1d4ed8;color:#ffffff;padding:12px 20px;border-radius:8px;text-decoration:none;font-weight:600;font-size:14px;'>Verify Email Address</a></p>"
        f"<p style='color:#64748b;font-size:12px;'>Verification token: <code>{raw_token}</code></p>"
        f"</div>"
    )
    await email_service.send_email(
        to_email=email,
        subject="QUIZVERSE Verification Link",
        body_text=f"Verify your email address:\n{verify_url}\nToken: {raw_token}\n",
        body_html=body_html,
        metadata={"type": "email_verification", "token": raw_token},
    )
    resp: Dict[str, Any] = {"message": "If an unverified account exists for that email, a new verification link has been sent."}
    if settings.APP_ENV.lower() in {"development", "test"} and settings.EMAIL_TRANSPORT == "local_outbox":
        resp["dev_verification_token"] = raw_token
    return resp


async def _issue_session_tokens(
    user: Dict[str, Any],
    family_id: Optional[str] = None,
    user_agent: Optional[str] = None,
    ip_address: Optional[str] = None,
) -> AuthTokenResponse:
    db = get_database()
    settings = get_settings()
    user_id = str(user["_id"])

    access_token, _, _ = create_access_token(user_id=user_id, email=user["email"], role=user["role"])
    refresh_token, r_jti, fid, r_exp = create_refresh_token(user_id=user_id, family_id=family_id)
    csrf_token = generate_csrf_token()

    await db["refresh_tokens"].insert_one(
        {
            "jti": r_jti,
            "family_id": fid,
            "user_id": user_id,
            "token_hash": hash_token(refresh_token),
            "revoked": False,
            "replaced_by": None,
            "user_agent": sanitize_text(user_agent or "", max_length=250) or None,
            "ip_address": ip_address,
            "created_at": datetime.now(timezone.utc),
            "expires_at": r_exp,
        }
    )

    return AuthTokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        csrf_token=csrf_token,
        user=_to_user_public(user),
    )


async def authenticate_user(
    payload: LoginRequest,
    user_agent: Optional[str] = None,
    ip_address: Optional[str] = None,
) -> AuthTokenResponse:
    db = get_database()
    settings = get_settings()
    email = payload.email.strip().lower()
    now = datetime.now(timezone.utc)

    user = await db["users"].find_one({"email": email})
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

    if user.get("status") == "suspended":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Your account has been suspended by an administrator")

    locked_until = user.get("locked_until")
    if locked_until:
        if locked_until.tzinfo is None:
            locked_until = locked_until.replace(tzinfo=timezone.utc)
        if locked_until > now:
            mins_left = max(1, int((locked_until - now).total_seconds() // 60) + 1)
            raise HTTPException(
                status_code=status.HTTP_423_LOCKED,
                detail=f"Account temporarily locked due to repeated failed attempts. Try again in {mins_left} minute(s).",
            )

    if not verify_password(payload.password, user["password_hash"]):
        updated_user = await db["users"].find_one_and_update(
            {"_id": user["_id"]},
            {"$inc": {"failed_login_attempts": 1}, "$set": {"updated_at": now}},
            return_document=True,
        )
        attempts = int((updated_user or {}).get("failed_login_attempts", 1))
        if attempts >= settings.MAX_FAILED_LOGIN_ATTEMPTS:
            await db["users"].update_one(
                {"_id": user["_id"]},
                {"$set": {"locked_until": now + timedelta(minutes=settings.ACCOUNT_LOCKOUT_MINUTES)}},
            )
            await record_audit_log(
                actor_id=str(user["_id"]),
                actor_email=email,
                action="account_locked",
                target_type="user",
                target_id=str(user["_id"]),
                details={"failed_attempts": attempts},
                ip_address=ip_address,
            )
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

    if settings.REQUIRE_EMAIL_VERIFICATION and not user.get("email_verified", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Email address is not verified. Please check your verification email.",
        )

    set_updates: Dict[str, Any] = {
        "failed_login_attempts": 0,
        "locked_until": None,
        "last_login_at": now,
        "updated_at": now,
    }
    if needs_rehash(user["password_hash"]):
        set_updates["password_hash"] = hash_password(payload.password)

    await db["users"].update_one({"_id": user["_id"]}, {"$set": set_updates})
    user.update(set_updates)

    await record_audit_log(
        actor_id=str(user["_id"]),
        actor_email=email,
        action="user_login",
        target_type="user",
        target_id=str(user["_id"]),
        ip_address=ip_address,
    )
    return await _issue_session_tokens(user, user_agent=user_agent, ip_address=ip_address)


async def rotate_refresh_token(
    raw_refresh_token: str,
    user_agent: Optional[str] = None,
    ip_address: Optional[str] = None,
) -> AuthTokenResponse:
    db = get_database()
    try:
        claims = decode_refresh_token(raw_refresh_token)
    except TokenValidationError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc

    token_digest = hash_token(raw_refresh_token)
    stored = await db["refresh_tokens"].find_one_and_update(
        {"token_hash": token_digest, "revoked": False},
        {"$set": {"revoked": True, "rotated_at": datetime.now(timezone.utc)}},
    )
    if not stored:
        existing_tok = await db["refresh_tokens"].find_one({"token_hash": token_digest})
        if existing_tok and existing_tok.get("revoked"):
            # Reuse detection: invalidate the entire token family immediately
            await db["refresh_tokens"].update_many(
                {"family_id": existing_tok["family_id"]},
                {"$set": {"revoked": True}},
            )
            await record_audit_log(
                actor_id=existing_tok["user_id"],
                actor_email="unknown",
                action="refresh_token_reuse_detected",
                target_type="refresh_family",
                target_id=existing_tok["family_id"],
                ip_address=ip_address,
            )
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Refresh token reuse detected. Session family has been revoked for security.",
            )
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh session not recognized")

    user = await db["users"].find_one({"_id": ObjectId(claims["sub"])})
    if not user or user.get("status") == "suspended":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User account unavailable")

    token_resp = await _issue_session_tokens(
        user,
        family_id=stored["family_id"],
        user_agent=user_agent,
        ip_address=ip_address,
    )
    await db["refresh_tokens"].update_one(
        {"_id": stored["_id"]},
        {"$set": {"replaced_by": hash_token(token_resp.refresh_token)}},
    )
    return token_resp


async def logout_user(user_id: str, raw_refresh_token: Optional[str] = None, all_sessions: bool = False) -> None:
    db = get_database()
    if all_sessions:
        await db["refresh_tokens"].update_many({"user_id": user_id}, {"$set": {"revoked": True}})
        return
    if raw_refresh_token:
        await db["refresh_tokens"].update_many(
            {"user_id": user_id, "token_hash": hash_token(raw_refresh_token)},
            {"$set": {"revoked": True}},
        )


async def request_password_reset(email_raw: str) -> Dict[str, Any]:
    db = get_database()
    settings = get_settings()
    email = email_raw.strip().lower()
    user = await db["users"].find_one({"email": email})
    msg = "If an account exists for that email, password reset instructions have been sent."

    if not user:
        return {"message": msg}

    now = datetime.now(timezone.utc)
    raw_token = generate_opaque_token(32)
    await db["users"].update_one(
        {"_id": user["_id"]},
        {
            "$set": {
                "password_reset_token_hash": hash_token(raw_token),
                "password_reset_expires_at": now + timedelta(hours=1),
                "updated_at": now,
            }
        },
    )
    reset_url = f"{settings.FRONTEND_URL}/reset-password?token={raw_token}"
    await email_service.send_email(
        to_email=email,
        subject="QUIZVERSE Password Reset Request",
        body_text=(
            f"Reset your QUIZVERSE password using the link below (valid for 1 hour):\n"
            f"{reset_url}\n\nReset token: {raw_token}\n"
        ),
        metadata={"type": "password_reset", "token": raw_token},
    )
    resp: Dict[str, Any] = {"message": msg}
    if settings.APP_ENV.lower() in {"development", "test"} and settings.EMAIL_TRANSPORT == "local_outbox":
        resp["dev_reset_token"] = raw_token
    return resp


async def reset_password(payload: ResetPasswordRequest) -> Dict[str, str]:
    db = get_database()
    now = datetime.now(timezone.utc)
    digest = hash_token(payload.token.strip())
    user = await db["users"].find_one({"password_reset_token_hash": digest})
    if not user:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired password reset token")

    exp = user.get("password_reset_expires_at")
    if exp and exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp and exp < now:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Password reset token has expired")

    await db["users"].update_one(
        {"_id": user["_id"]},
        {
            "$set": {
                "password_hash": hash_password(payload.new_password),
                "password_reset_token_hash": None,
                "password_reset_expires_at": None,
                "failed_login_attempts": 0,
                "locked_until": None,
                "updated_at": now,
            }
        },
    )
    # Revoke all existing sessions upon password reset
    await db["refresh_tokens"].update_many({"user_id": str(user["_id"])}, {"$set": {"revoked": True}})
    await record_audit_log(
        actor_id=str(user["_id"]),
        actor_email=user["email"],
        action="password_reset_completed",
        target_type="user",
        target_id=str(user["_id"]),
    )
    return {"message": "Password reset successfully. All previous sessions have been revoked."}


async def update_user_profile(user_doc: Dict[str, Any], payload: ProfileUpdateRequest) -> UserPublicResponse:
    db = get_database()
    updates: Dict[str, Any] = {"updated_at": datetime.now(timezone.utc)}
    if payload.full_name is not None:
        updates["full_name"] = sanitize_text(payload.full_name, max_length=100)
    if payload.bio is not None:
        updates["bio"] = sanitize_text(payload.bio, max_length=400)
    if payload.organization is not None:
        updates["organization"] = sanitize_text(payload.organization, max_length=120)
    if payload.preferred_difficulty is not None:
        updates["preferred_difficulty"] = sanitize_text(payload.preferred_difficulty, max_length=32).lower()

    await db["users"].update_one({"_id": user_doc["_id"]}, {"$set": updates})
    updated = await db["users"].find_one({"_id": user_doc["_id"]})
    return _to_user_public(updated)


async def change_user_password(user_doc: Dict[str, Any], payload: ChangePasswordRequest) -> Dict[str, str]:
    db = get_database()
    if not verify_password(payload.current_password, user_doc["password_hash"]):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect")
    await db["users"].update_one(
        {"_id": user_doc["_id"]},
        {"$set": {"password_hash": hash_password(payload.new_password), "updated_at": datetime.now(timezone.utc)}},
    )
    await db["refresh_tokens"].update_many({"user_id": str(user_doc["_id"])}, {"$set": {"revoked": True}})
    return {"message": "Password updated successfully."}


async def list_user_sessions(user_id: str) -> List[Dict[str, Any]]:
    db = get_database()
    cursor = db["refresh_tokens"].find({"user_id": user_id}).sort("created_at", -1).limit(25)
    docs = await cursor.to_list(length=25)
    return [serialize_doc(d) for d in docs]


async def revoke_session_by_jti(user_id: str, jti: str) -> Dict[str, str]:
    db = get_database()
    res = await db["refresh_tokens"].update_one({"user_id": user_id, "jti": jti}, {"$set": {"revoked": True}})
    if res.matched_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
    return {"message": "Session revoked"}
