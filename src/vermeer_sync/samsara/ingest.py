"""Readings ingestion execution with a visible org-license failure path."""

from typing import Any

from vermeer_sync.db import samsara_links as links_repo
from vermeer_sync.samsara.client import SamsaraClient
from vermeer_sync.samsara.readings import build_readings

LICENSE_MESSAGE = (
    "Organization is not licensed for readings ingestion "
    "(Samsara account-level; contact Samsara to enable). "
    "Assets and notes still update; telemetry ingestion is blocked."
)


class ReadingsNotLicensed(RuntimeError):
    """The Samsara org lacks the readings-ingestion license."""


async def ingest_readings(
    client: SamsaraClient, asset: dict[str, Any], samsara_id: str, link: dict | None
) -> int:
    """Post newer-than-last datapoints; raise ReadingsNotLicensed if blocked."""
    points = build_readings(asset, samsara_id, (link or {}).get("last_readings") or {})
    if not points:
        return 0
    try:
        await client.post_readings(points)
    except Exception as error:
        if "not licensed" in str(error):
            raise ReadingsNotLicensed(LICENSE_MESSAGE) from error
        raise
    await links_repo.set_last_readings(
        asset["asset_id"], {p["readingId"]: p["happenedAtTime"] for p in points}
    )
    return len(points)
