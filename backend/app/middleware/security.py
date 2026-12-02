"""ASGI security middleware and sliding-window rate limiting."""

import asyncio
from collections import defaultdict, deque
import ipaddress
import json
import time
from typing import Deque, Dict, Tuple
import uuid
from fastapi import HTTPException, Request, Response, status
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from app.core.config import get_settings
from app.core.logging import request_id_ctx, user_id_ctx
from app.security.sanitizer import UnsafeInputError, assert_no_nosql_injection


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Attach hardened security headers including CSP on every HTTP response."""

    async def dispatch(self, request: Request, call_next) -> Response:
        req_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        tok_req = request_id_ctx.set(req_id)
        tok_usr = user_id_ctx.set("-")
        try:
            response = await call_next(request)
        finally:
            request_id_ctx.reset(tok_req)
            user_id_ctx.reset(tok_usr)

        settings = get_settings()
        is_prod = settings.APP_ENV.lower() == "production"
        connect_src = "'self' wss:" if is_prod else "'self' ws: wss:"
        response.headers["X-Request-ID"] = req_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(self), microphone=(self), geolocation=()"
        response.headers["Cache-Control"] = "no-store" if request.url.path.startswith("/api/") else "public, max-age=300"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "img-src 'self' data: blob:; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            "font-src 'self' https://fonts.gstatic.com data:; "
            "script-src 'self'; "
            f"connect-src {connect_src}; "
            "frame-ancestors 'none'; "
            "base-uri 'self';"
        )
        if settings.COOKIE_SECURE:
            response.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains; preload"
        return response


class RequestGuardMiddleware(BaseHTTPMiddleware):
    """Enforce payload size limits and scan JSON bodies for NoSQL injection keys."""

    async def dispatch(self, request: Request, call_next) -> Response:
        settings = get_settings()
        path = request.url.path
        is_upload = "import" in path or "proctoring/frame" in path or "proctoring/camera-check" in path
        max_bytes = max(settings.MAX_UPLOAD_BYTES, 4_500_000) if is_upload else settings.MAX_JSON_BODY_BYTES

        content_length = request.headers.get("content-length")
        if content_length:
            try:
                if int(content_length) > max_bytes:
                    return JSONResponse(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        content={"detail": "Request payload exceeds maximum allowed size"},
                    )
            except ValueError:
                return JSONResponse(status_code=400, content={"detail": "Invalid Content-Length header"})

        content_type = request.headers.get("content-type", "")
        if request.method in {"POST", "PUT", "PATCH"} and "application/json" in content_type:
            body = await request.body()
            if len(body) > max_bytes:
                return JSONResponse(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    content={"detail": "Request payload exceeds maximum allowed size"},
                )
            if body:
                try:
                    parsed = json.loads(body)
                    assert_no_nosql_injection(parsed)
                except UnsafeInputError as exc:
                    return JSONResponse(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        content={"detail": f"Unsafe request payload rejected: {exc}"},
                    )
                except json.JSONDecodeError:
                    return JSONResponse(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        content={"detail": "Malformed JSON body"},
                    )

        # Also validate query parameter keys against NoSQL operator keys
        for qk in request.query_params.keys():
            if qk.startswith("$") or "." in qk:
                return JSONResponse(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    content={"detail": "Disallowed query parameter key"},
                )

        return await call_next(request)


class SlidingWindowRateLimiter:
    """Async thread-safe sliding window rate limiter with bounded bucket eviction."""

    def __init__(self, max_buckets: int = 10000) -> None:
        self._buckets: Dict[Tuple[str, str], Deque[float]] = defaultdict(deque)
        self._lock = asyncio.Lock()
        self._max_buckets = max_buckets
        self._checks_since_prune = 0

    async def check(self, key: str, bucket: str, limit: int, window_seconds: int = 60) -> None:
        now = time.monotonic()
        cutoff = now - window_seconds
        async with self._lock:
            self._checks_since_prune += 1
            if self._checks_since_prune >= 500 or len(self._buckets) > self._max_buckets:
                stale_keys = [
                    k for k, vals in self._buckets.items() if not vals or vals[-1] < (now - max(window_seconds, 300))
                ]
                for k in stale_keys:
                    self._buckets.pop(k, None)
                self._checks_since_prune = 0

            dq = self._buckets[(bucket, key)]
            while dq and dq[0] <= cutoff:
                dq.popleft()
            if len(dq) >= limit:
                retry_after = max(1, int(window_seconds - (now - dq[0])))
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Rate limit exceeded. Please slow down and try again shortly.",
                    headers={"Retry-After": str(retry_after)},
                )
            dq.append(now)

    async def reset(self) -> None:
        async with self._lock:
            self._buckets.clear()


rate_limiter = SlidingWindowRateLimiter()


def _is_trusted_proxy_ip(host: str) -> bool:
    if not host:
        return False
    if host in {"127.0.0.1", "::1", "testclient"}:
        return True
    try:
        ip_obj = ipaddress.ip_address(host)
        return ip_obj.is_private or ip_obj.is_loopback
    except ValueError:
        return False


def client_ip(request: Request) -> str:
    peer = request.client.host if request.client else "unknown"
    if _is_trusted_proxy_ip(peer):
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            parts = [p.strip() for p in forwarded.split(",") if p.strip()]
            for candidate in reversed(parts):
                try:
                    ip_obj = ipaddress.ip_address(candidate)
                    if not (ip_obj.is_private or ip_obj.is_loopback):
                        return candidate
                except ValueError:
                    continue
            if parts:
                return parts[-1]
        real_ip = request.headers.get("x-real-ip")
        if real_ip:
            return real_ip.strip()
    return peer
