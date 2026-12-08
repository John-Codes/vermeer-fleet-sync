"""Sync run documents: one document per pull attempt."""

from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import uuid4

from pymongo import DESCENDING

from vermeer_sync.db.mongo import get_db

COLLECTION = "sync_runs"


def _public(document: dict[str, Any] | None) -> dict[str, Any] | None:
    """Convert a run document to a JSON-friendly dict with a duration."""
    if document is None:
        return None
    result = dict(document)
    result["id"] = str(result.pop("_id"))
    started = result.get("started_at")
    finished = result.get("finished_at")
    if started and finished:
        result["duration_ms"] = round((finished - started).total_seconds() * 1000)
    return result


async def start_run(trigger: str) -> str:
    """Insert a running sync run and return its generated `run_id`."""
    run_id = uuid4().hex
    await get_db()[COLLECTION].insert_one(
        {
            "run_id": run_id,
            "trigger": trigger,
            "status": "running",
            "started_at": datetime.now(timezone.utc),
            "finished_at": None,
            "asset_count": 0,
            "upserted_count": 0,
            "error_summary": None,
            "dry_run": False,
        }
    )
    return run_id


async def finish_run(
    run_id: str,
    status: str,
    *,
    asset_count: int = 0,
    upserted_count: int = 0,
    error_summary: str | None = None,
    dry_run: bool = False,
) -> None:
    """Mark a run as finished with its final counts and error summary."""
    await get_db()[COLLECTION].update_one(
        {"run_id": run_id},
        {
            "$set": {
                "status": status,
                "finished_at": datetime.now(timezone.utc),
                "asset_count": asset_count,
                "upserted_count": upserted_count,
                "error_summary": error_summary,
                "dry_run": dry_run,
            }
        },
    )


async def get_run(run_id: str) -> dict[str, Any] | None:
    """Return one run by its `run_id`, or None."""
    document = await get_db()[COLLECTION].find_one({"run_id": run_id})
    return _public(document)


async def set_alert(run_id: str, outcome: dict[str, Any]) -> None:
    """Record the email-alert outcome on the run document (additive)."""
    await get_db()[COLLECTION].update_one(
        {"run_id": run_id}, {"$set": {"alert": outcome}}
    )


async def latest_run(trigger: str | None = None) -> dict[str, Any] | None:
    """Return the most recent run (optionally by trigger), or None."""
    filters = {"trigger": trigger} if trigger else {}
    document = await get_db()[COLLECTION].find_one(
        filters, sort=[("started_at", DESCENDING)]
    )
    return _public(document)


async def count_runs() -> int:
    """Return the total number of recorded sync runs."""
    return await get_db()[COLLECTION].count_documents({})


async def list_since(hours: int = 24, limit: int = 100) -> list[dict[str, Any]]:
    """Return runs started in the last `hours`, newest first."""
    since = datetime.now(timezone.utc) - timedelta(hours=hours)
    cursor = (
        get_db()[COLLECTION]
        .find({"started_at": {"$gte": since}})
        .sort("started_at", DESCENDING)
        .limit(limit)
    )
    return [_public(document) async for document in cursor]


async def set_warnings(run_id: str, warnings: list[str]) -> None:
    """Record captured sync warnings on the run document (additive)."""
    await get_db()[COLLECTION].update_one(
        {"run_id": run_id}, {"$set": {"warnings": warnings}}
    )


async def count_failed_runs_since_start_of_day() -> int:
    """Return failed runs started since 00:00 UTC today."""
    today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    return await get_db()[COLLECTION].count_documents(
        {"status": "failed", "started_at": {"$gte": today}}
    )
