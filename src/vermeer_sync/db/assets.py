"""Asset documents: upsert, search, and read."""

import re
from datetime import datetime, timezone
from typing import Any

from pymongo import DESCENDING, UpdateOne

from vermeer_sync.db.mongo import get_db

COLLECTION = "assets"


def _public(document: dict[str, Any]) -> dict[str, Any]:
    """Convert a Mongo document to a JSON-friendly dict with string `id`."""
    result = dict(document)
    result["id"] = str(result.pop("_id"))
    return result


async def upsert_assets(assets: list[dict[str, Any]]) -> int:
    """Upsert normalized assets by `asset_id`; return the number processed."""
    if not assets:
        return 0
    now = datetime.now(timezone.utc)
    operations = []
    for asset in assets:
        fields = {key: value for key, value in asset.items() if key != "asset_id"}
        operations.append(
            UpdateOne(
                {"asset_id": asset["asset_id"]},
                {
                    "$set": {**fields, "last_synced_at": now},
                    "$setOnInsert": {"first_seen_at": now},
                },
                upsert=True,
            )
        )
    await get_db()[COLLECTION].bulk_write(operations, ordered=False)
    return len(assets)


async def search_assets(
    query: str | None = None,
    limit: int = 20,
    not_reporting: bool | None = None,
) -> list[dict[str, Any]]:
    """Search assets by text and reporting state; newest report first."""
    filters: dict[str, Any] = {}
    if query:
        pattern = re.compile(re.escape(query), re.IGNORECASE)
        filters["$or"] = [
            {"vin": pattern},
            {"serial_no": pattern},
            {"name": pattern},
            {"make": pattern},
            {"model": pattern},
        ]
    if not_reporting is not None:
        filters["not_reporting"] = not_reporting
    cursor = (
        get_db()[COLLECTION]
        .find(filters)
        .sort([("last_report_at", DESCENDING), ("name", 1)])
        .limit(limit)
    )
    return [_public(document) async for document in cursor]


async def get_asset(asset_id: str) -> dict[str, Any] | None:
    """Return one asset by its `asset_id` (VIN or `serial:<serial>`)."""
    document = await get_db()[COLLECTION].find_one({"asset_id": asset_id})
    return _public(document) if document else None


async def count_assets() -> int:
    """Return the total number of stored assets."""
    return await get_db()[COLLECTION].count_documents({})


async def count_telemetry_assets() -> int:
    """Return the number of assets that currently report telemetry."""
    return await get_db()[COLLECTION].count_documents({"has_telemetry": True})


async def count_not_reporting_assets() -> int:
    """Return the number of registered assets whose telemetry is not reporting."""
    return await get_db()[COLLECTION].count_documents({"not_reporting": True})
