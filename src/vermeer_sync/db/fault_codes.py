"""Fault code documents: store and query active fault codes per asset."""

from datetime import datetime, timezone
from typing import Any

from pymongo import ASCENDING, DESCENDING

from vermeer_sync.db.mongo import get_db

COLLECTION = "fault_codes"


def _public(document: dict[str, Any]) -> dict[str, Any]:
    """Convert a fault-code document to a JSON-friendly dict."""
    result = dict(document)
    result["id"] = str(result.pop("_id"))
    return result


async def replace_asset_faults(asset_id: str, faults: list[dict[str, Any]]) -> int:
    """Replace stored fault codes for one asset; return the number stored."""
    collection = get_db()[COLLECTION]
    await collection.delete_many({"asset_id": asset_id})
    if not faults:
        return 0
    now = datetime.now(timezone.utc)
    docs = [{**fault, "asset_id": asset_id, "synced_at": now} for fault in faults]
    await collection.insert_many(docs)
    return len(docs)


async def list_faults_for_asset(asset_id: str, limit: int = 100) -> list[dict[str, Any]]:
    """Return stored fault codes for one asset, newest first."""
    cursor = (
        get_db()[COLLECTION]
        .find({"asset_id": asset_id})
        .sort([("last_seen_at", DESCENDING), ("code_identifier", ASCENDING)])
        .limit(limit)
    )
    return [_public(doc) async for doc in cursor]


async def search_faults(
    query: str | None = None, limit: int = 50
) -> list[dict[str, Any]]:
    """Return stored fault codes, optionally filtered by asset/model text."""
    filters: dict[str, Any] = {}
    if query:
        filters = {"$or": [
            {"asset_name": {"$regex": query, "$options": "i"}},
            {"model": {"$regex": query, "$options": "i"}},
            {"code_identifier": {"$regex": query, "$options": "i"}},
            {"description": {"$regex": query, "$options": "i"}},
        ]}
    cursor = (
        get_db()[COLLECTION]
        .find(filters)
        .sort([("last_seen_at", DESCENDING)])
        .limit(limit)
    )
    return [_public(doc) async for doc in cursor]


async def count_fault_codes() -> int:
    """Return the total number of stored fault-code documents."""
    return await get_db()[COLLECTION].count_documents({})


async def count_assets_with_faults() -> int:
    """Return the number of distinct assets that have stored fault codes."""
    values = await get_db()[COLLECTION].distinct("asset_id")
    return len(values)
