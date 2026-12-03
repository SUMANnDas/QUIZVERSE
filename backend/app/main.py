"""QUIZVERSE FastAPI Application Entrypoint."""

from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1 import admin, analytics, assessments, auth, exams, notifications, personality, proctoring, shares, ws
from app.core.config import get_settings
from app.core.database import close_mongo_connection, connect_to_mongo
from app.core.logging import configure_logging, get_logger
from app.core.seed import (
    ensure_default_assessments,
    ensure_default_system_settings,
    seed_curated_questions_if_empty,
)
from app.middleware.security import RequestGuardMiddleware, SecurityHeadersMiddleware

logger = get_logger("quizverse.main")


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    configure_logging(debug=settings.DEBUG)
    await connect_to_mongo()
    await ensure_default_system_settings()
    await ensure_default_assessments()
    await seed_curated_questions_if_empty()
    yield
    await close_mongo_connection()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="QUIZVERSE Assessment Platform API",
        version="1.0.0",
        docs_url="/api/docs" if settings.APP_ENV != "production" else None,
        redoc_url="/api/redoc" if settings.APP_ENV != "production" else None,
        lifespan=lifespan,
    )

    app.add_middleware(RequestGuardMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_origin_regex=settings.CORS_ORIGIN_REGEX or None,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-CSRF-Token", "X-Request-ID"],
    )
    app.add_middleware(SecurityHeadersMiddleware)

    @app.exception_handler(Exception)
    async def safe_unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        if isinstance(exc, HTTPException):
            return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})
        logger.error("Unhandled internal error", exc_info=exc, extra={"extra_data": {"path": request.url.path}})
        return JSONResponse(status_code=500, content={"detail": "An internal server error occurred"})

    @app.get("/health")
    async def health_check() -> dict:
        return {"status": "healthy", "service": settings.APP_NAME}

    prefix = settings.API_V1_PREFIX
    app.include_router(auth.router, prefix=prefix)
    app.include_router(assessments.router, prefix=prefix)
    app.include_router(exams.router, prefix=prefix)
    app.include_router(personality.router, prefix=prefix)
    app.include_router(proctoring.router, prefix=prefix)
    app.include_router(analytics.router, prefix=prefix)
    app.include_router(notifications.router, prefix=prefix)
    app.include_router(admin.router, prefix=prefix)
    app.include_router(shares.router, prefix=prefix)
    app.include_router(ws.router, prefix=prefix)

    return app


app = create_app()
