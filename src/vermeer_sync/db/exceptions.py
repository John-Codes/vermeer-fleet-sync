"""Exception documents: detailed failure records for debugging and tool callers."""

import traceback
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import uuid4

from pymongo import DESCENDING

from vermeer_sync.db.mongo import get_db
from vermeer_sync.redaction import redact_payload, redact_text, redact_value

COLLECTION = "exceptions"


def _public(document: dict[str, Any]) -> dict[str, Any]:
    """Convert an exception document to a JSON-friendly dict with string `id`."""
    result = dict(document)
    result["id"] = str(result.pop("_id"))
    return result


async def record_exception(
    *,
    run_id: str | None,
    stage: str,
    error: BaseException,
    context: dict[str, Any] | None = None,
    payload_snippet: str | None = None,
) -> str:
    """Insert one redacted exception document and return its `exception_id`."""
    exception_id = uuid4().hex
    formatted = "".join(
        traceback.format_exception(type(error), error, error.__traceback__)
    )
    await get_db()[COLLECTION].insert_one(
        {
            "exception_id": exception_id,
            "run_id": run_id,
            "timestamp": datetime.now(timezone.utc),
            "stage": stage,
            "exception_type": type(error).__name__,
            "message": redact_text(str(error))[:1000],
            "traceback": redact_text(formatted)[:8000],
            "context": redact_value(context or {}),
            "payload_snippet": redact_payload(payload_snippet) if payload_snippet else None,
        }
    )
    return exception_id


async def list_recent_exceptions(limit: int = 5) -> list[dict[str, Any]]:
    """Return the most recent exception documents, newest first."""
    cursor = get_db()[COLLECTION].find({}).sort("timestamp", DESCENDING).limit(limit)
    return [_public(document) async for document in cursor]


async def list_for_run(run_id: str) -> list[dict[str, Any]]:
    """Return all exceptions recorded for one run, oldest first."""
    cursor = get_db()[COLLECTION].find({"run_id": run_id}).sort("timestamp", 1)
    return [_public(document) async for document in cursor]


async def latest_exception() -> dict[str, Any] | None:
    """Return the most recent exception document, or None."""
    document = await get_db()[COLLECTION].find_one(
        {}, sort=[("timestamp", DESCENDING)]
    )
    return _public(document) if document else None


async def list_since(hours: int = 24, limit: int = 50) -> list[dict[str, Any]]:
    """Return exceptions from the last `hours`, newest first."""
    since = datetime.now(timezone.utc) - timedelta(hours=hours)
    cursor = (
        get_db()[COLLECTION]
        .find({"timestamp": {"$gte": since}})
        .sort("timestamp", DESCENDING)
        .limit(limit)
    )
    return [_public(document) async for document in cursor]


async def count_since(hours: int = 24) -> int:
    """Return the number of exceptions recorded in the last `hours` hours."""
    since = datetime.now(timezone.utc) - timedelta(hours=hours)
    return await get_db()[COLLECTION].count_documents({"timestamp": {"$gte": since}})
