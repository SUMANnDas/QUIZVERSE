"""Authentication, authorization, RBAC, token rotation, lockout, NoSQL injection, and rate-limit tests."""

import pytest
from app.core.config import get_settings


async def _register_and_verify(client, email: str, password: str = "StrongPass!2026", name: str = "Test Candidate"):
    reg = await client.post(
        "/api/v1/auth/register",
        json={"full_name": name, "email": email, "password": password},
    )
    assert reg.status_code == 201
    token = reg.json().get("dev_verification_token")
    assert token
    # Unverified login must fail
    pre_login = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert pre_login.status_code == 403

    ver = await client.post("/api/v1/auth/verify-email", json={"token": token})
    assert ver.status_code == 200
    login = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200
    return login.json()


@pytest.mark.asyncio
async def test_registration_verification_login_and_refresh_reuse_detection(client):
    tokens = await _register_and_verify(client, "learner1@example.com")
    access_1 = tokens["access_token"]
    refresh_1 = tokens["refresh_token"]

    me = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {access_1}"})
    assert me.status_code == 200
    assert me.json()["role"] == "user"

    # Rotate refresh token legitimately
    rot = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_1})
    assert rot.status_code == 200
    refresh_2 = rot.json()["refresh_token"]
    assert refresh_2 != refresh_1

    # Replay old refresh_1 -> triggers reuse detection and revokes entire family
    replay = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_1})
    assert replay.status_code == 401

    # Even refresh_2 must now be revoked!
    after_revoked = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_2})
    assert after_revoked.status_code == 401


@pytest.mark.asyncio
async def test_account_lockout_and_password_reset(client):
    await _register_and_verify(client, "lockme@example.com")
    settings = get_settings()

    for _ in range(settings.MAX_FAILED_LOGIN_ATTEMPTS):
        bad = await client.post("/api/v1/auth/login", json={"email": "lockme@example.com", "password": "WrongPassword!1"})
        assert bad.status_code == 401

    locked = await client.post("/api/v1/auth/login", json={"email": "lockme@example.com", "password": "StrongPass!2026"})
    assert locked.status_code == 423

    # Password reset clears lockout and updates password
    forgot = await client.post("/api/v1/auth/forgot-password", json={"email": "lockme@example.com"})
    assert forgot.status_code == 200
    reset_tok = forgot.json().get("dev_reset_token")
    assert reset_tok

    reset = await client.post("/api/v1/auth/reset-password", json={"token": reset_tok, "new_password": "NewStrongPass!2026"})
    assert reset.status_code == 200

    login_ok = await client.post("/api/v1/auth/login", json={"email": "lockme@example.com", "password": "NewStrongPass!2026"})
    assert login_ok.status_code == 200


@pytest.mark.asyncio
async def test_security_rbac_invalid_jwt_nosql_injection_and_rate_limit(client):
    tokens = await _register_and_verify(client, "usersec@example.com")
    user_hdr = {"Authorization": f"Bearer {tokens['access_token']}"}

    # Role escalation / unauthorized admin access blocked
    for path in ("/api/v1/admin/users", "/api/v1/admin/analytics", "/api/v1/admin/settings"):
        r = await client.get(path, headers=user_hdr)
        assert r.status_code == 403

    # Unauthenticated access blocked
    unauth = await client.get("/api/v1/analytics/dashboard")
    assert unauth.status_code == 401

    # Tampered / invalid JWT rejected
    bad_jwt = await client.get("/api/v1/auth/me", headers={"Authorization": "Bearer eyJhbGciOiJIUzI1NiJ9.bad.sig"})
    assert bad_jwt.status_code == 401

    # NoSQL injection payload rejected at middleware
    nosql_body = await client.post("/api/v1/auth/login", json={"email": {"$ne": ""}, "password": "x"})
    assert nosql_body.status_code == 400

    nosql_query = await client.get("/api/v1/admin/users?$where=1==1", headers=user_hdr)
    assert nosql_query.status_code == 400

    # Rate limit triggers 429 on rapid auth attempts
    hit_429 = False
    for _ in range(25):
        resp = await client.post("/api/v1/auth/login", json={"email": "nobody@example.com", "password": "x"})
        if resp.status_code == 429:
            hit_429 = True
            break
    assert hit_429 is True
