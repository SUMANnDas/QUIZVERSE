"""CLI tool to validate and import JSON or CSV question datasets into MongoDB."""

import argparse
import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.core.database import close_mongo_connection, connect_to_mongo  # noqa: E402
from app.services.question_service import import_question_records, parse_csv_questions  # noqa: E402


async def run_import(file_path: Path, source_label: str) -> None:
    await connect_to_mongo()
    text = file_path.read_text(encoding="utf-8")
    if file_path.suffix.lower() == ".csv":
        records = parse_csv_questions(text)
    else:
        parsed = json.loads(text)
        records = parsed if isinstance(parsed, list) else parsed.get("questions", [])
    result = await import_question_records(records, source_label=source_label, is_seed=False)
    print(f"Imported: {result.imported_count}, Duplicates: {result.duplicate_count}, Rejected: {result.rejected_count}")
    if result.errors:
        print("Errors:", result.errors[:5])
    await close_mongo_connection()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Import JSON/CSV dataset into QUIZVERSE")
    parser.add_argument("file", type=Path, help="Path to .json or .csv dataset")
    parser.add_argument("--source", default="cli_dataset_import", help="Source attribution label")
    args = parser.parse_args()
    asyncio.run(run_import(args.file, args.source))
