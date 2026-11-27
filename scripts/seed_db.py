"""CLI script to initialize MongoDB indexes, seed curated questions, assessments, settings, and optional env-configured admin."""

import asyncio
import sys
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
sys.path.insert(0, str(ROOT / "backend"))

from app.core.database import close_mongo_connection, connect_to_mongo  # noqa: E402
from app.core.seed import (  # noqa: E402
    ensure_default_assessments,
    ensure_default_system_settings,
    seed_admin_account_from_env,
    seed_curated_questions_if_empty,
)


async def main() -> None:
    await connect_to_mongo()
    await ensure_default_system_settings()
    await ensure_default_assessments()
    imported = await seed_curated_questions_if_empty()
    await seed_admin_account_from_env()
    print(f"Database initialized. Newly imported seed questions: {imported}")
    await close_mongo_connection()


if __name__ == "__main__":
    asyncio.run(main())
