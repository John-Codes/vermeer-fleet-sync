"""Query stored assets that have explained data gaps."""

from typing import Any

from vermeer_sync.db.mongo import get_db


def _public(document: dict[str, Any]) -> dict[str, Any]:
    """Convert a gap document to a JSON-friendly dict without the raw payload."""
    result = dict(document)
    result["id"] = str(result.pop("_id"))
    result.pop("raw", None)
    return result


async def list_gap_assets(
    asset_id: str | None = None, limit: int = 100
) -> list[dict[str, Any]]:
    """Return assets with non-empty data_gaps, optionally one exact asset."""
    filters: dict[str, Any] = {"data_gaps": {"$exists": True, "$ne": {}}}
    if asset_id:
        filters["asset_id"] = asset_id
    cursor = (
        get_db().assets.find(filters, {"raw": 0}).sort([("name", 1)]).limit(limit)
    )
    return [_public(document) async for document in cursor]


async def count_gap_assets() -> int:
    """Return how many stored assets have at least one explained gap."""
    return await get_db().assets.count_documents(
        {"data_gaps": {"$exists": True, "$ne": {}}}
    )
