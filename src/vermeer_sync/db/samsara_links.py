"""Links: Vermeer asset ids to the Samsara assets this bridge created."""

from datetime import datetime, timezone
from typing import Any

from vermeer_sync.db.mongo import get_db

COLLECTION = "samsara_links"


def _public(document: dict[str, Any]) -> dict[str, Any]:
    result = dict(document)
    result["id"] = str(result.pop("_id"))
    return result


async def upsert_link(vermeer_asset_id: str, samsara_asset_id: str) -> None:
    """Record that we created this Samsara asset for this Vermeer asset."""
    now = datetime.now(timezone.utc)
    await get_db()[COLLECTION].update_one(
        {"vermeer_asset_id": vermeer_asset_id},
        {
            "$set": {
                "samsara_asset_id": samsara_asset_id,
                "created_by_us": True,
                "updated_at": now,
            },
            "$setOnInsert": {"created_at": now, "last_readings": {}},
        },
        upsert=True,
    )


async def get_link(vermeer_asset_id: str) -> dict[str, Any] | None:
    document = await get_db()[COLLECTION].find_one(
        {"vermeer_asset_id": vermeer_asset_id}
    )
    return _public(document) if document else None


async def all_links() -> list[dict[str, Any]]:
    return [_public(d) async for d in get_db()[COLLECTION].find({})]


async def set_last_readings(vermeer_asset_id: str, series_ts: dict[str, Any]) -> None:
    """Merge per-series last-ingested timestamps (monotonicity guard)."""
    await get_db()[COLLECTION].update_one(
        {"vermeer_asset_id": vermeer_asset_id},
        {"$set": {f"last_readings.{k}": v for k, v in series_ts.items()}},
    )


async def count_links() -> int:
    return await get_db()[COLLECTION].count_documents({"created_by_us": True})
