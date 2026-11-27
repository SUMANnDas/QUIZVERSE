"""Pytest fixtures providing isolated in-memory MongoDB (mongomock-motor) and FastAPI ASGI test client."""

from datetime import datetime, timezone
import os
from pathlib import Path
import sys
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from mongomock_motor import AsyncMongoMockClient

# Keep automated test suite strictly offline using local_outbox regardless of local .env SMTP settings
os.environ["EMAIL_TRANSPORT"] = "local_outbox"
os.environ["APP_ENV"] = "test"

ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT / "backend"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.database import db_manager, ensure_indexes_and_validators  # noqa: E402
from app.core.seed import (  # noqa: E402
    ensure_default_assessments,
    ensure_default_system_settings,
    seed_curated_questions_if_empty,
)
from app.main import create_app  # noqa: E402
from app.middleware.security import rate_limiter  # noqa: E402
from app.security.hashing import hash_password  # noqa: E402


@pytest_asyncio.fixture
async def test_app():
    await rate_limiter.reset()
    mock_client = AsyncMongoMockClient()
    mock_db = mock_client["quizverse_test"]
    db_manager.client = mock_client
    db_manager.db = mock_db
    db_manager.supports_transactions = False

    await ensure_indexes_and_validators(mock_db)
    await ensure_default_system_settings()
    await ensure_default_assessments()
    await seed_curated_questions_if_empty()

    now = datetime.now(timezone.utc)
    await mock_db["users"].insert_one(
        {
            "full_name": "Test Administrator",
            "email": "admin@example.com",
            "password_hash": hash_password("AdminPass!2026"),
            "role": "admin",
            "status": "active",
            "email_verified": True,
            "failed_login_attempts": 0,
            "locked_until": None,
            "preferred_difficulty": "medium",
            "created_at": now,
            "updated_at": now,
        }
    )

    app = create_app()
    # Disable lifespan startup DB override because fixture already injects mock_db
    app.router.lifespan_context = None
    yield app

    db_manager.client = None
    db_manager.db = None


@pytest_asyncio.fixture
async def client(test_app):
    transport = ASGITransport(app=test_app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac
