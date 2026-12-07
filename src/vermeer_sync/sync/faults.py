"""Normalize and fetch Vermeer fault-code events for assets."""

from datetime import datetime, timedelta, timezone
from typing import Any

from vermeer_sync.db import exceptions as exceptions_repo
from vermeer_sync.db import fault_codes as fault_repo
from vermeer_sync.logging_setup import get_logger
from vermeer_sync.sync.values import parse_datetime
from vermeer_sync.vermeer.client import VermeerClient

FAULT_WINDOW_DAYS = 7


def _fault_window() -> tuple[str, str]:
    """Return the ISO start/end window used for active fault lookups."""
    now = datetime.now(timezone.utc)
    start = (now - timedelta(days=FAULT_WINDOW_DAYS)).strftime("%Y-%m-%dT%H:%M:%S.0000000")
    end = (now + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%S.0000000")
    return start, end


def normalize_fault(event: dict[str, Any], asset: dict[str, Any]) -> dict[str, Any] | None:
    """Build a stored fault-code document from one API event."""
    code = event.get("CodeIdentifier")
    if not code:
        return None
    document = {
        "asset_id": asset["asset_id"],
        "asset_name": asset.get("name"),
        "vin": asset.get("vin"),
        "model": asset.get("model"),
        "code_identifier": str(code),
        "severity": event.get("CodeSeverity"),
        "description": event.get("CodeDescription"),
        "last_seen_at": parse_datetime(event.get("Datetime")),
        "occurrence_count": 1,
        "source": "vermeer:v1/Fleet/Equipment/Faults",
    }
    if document["description"] is None:
        document["data_gaps"] = {"description": "not_provided_by_api"}
    return document


def latest_by_code(events: list[dict[str, Any]], asset: dict[str, Any]) -> list[dict[str, Any]]:
    """Deduplicate fault events by code identifier, keeping the latest."""
    latest: dict[str, dict[str, Any]] = {}
    for event in events:
        doc = normalize_fault(event, asset)
        if doc is None:
            continue
        key = doc["code_identifier"]
        current = latest.get(key)
        doc_time = doc.get("last_seen_at")
        cur_time = current.get("last_seen_at") if current else None
        if current is None or (doc_time and (cur_time is None or doc_time >= cur_time)):
            if doc.get("description") or not (current and current.get("description")):
                latest[key] = doc
            elif current:
                current["last_seen_at"] = doc_time or current["last_seen_at"]
    return list(latest.values())


async def sync_faults_for_assets(
    client: VermeerClient, assets: list[dict[str, Any]], run_id: str = ""
) -> tuple[int, list[dict[str, Any]]]:
    """Fetch and store active fault codes; return (count stored, fetch errors).

    Every per-asset failure is logged, persisted as a `vermeer_faults`
    exception, and returned so callers and alerts can surface it.
    """
    log = get_logger(__name__)
    start, end = _fault_window()
    stored = 0
    errors: list[dict[str, Any]] = []
    for asset in assets:
        vin = asset.get("vin")
        if not vin or not asset.get("has_telemetry"):
            continue
        if not asset.get("fault_count"):
            await fault_repo.replace_asset_faults(asset["asset_id"], [])
            continue
        try:
            events = await client.get_faults(vin, start, end)
            docs = latest_by_code(events, asset)
            stored += await fault_repo.replace_asset_faults(asset["asset_id"], docs)
        except Exception as error:  # noqa: BLE001 - fault fetch should not fail sync
            log.warning("fault fetch failed for %s: %s", vin, error)
            errors.append({
                "asset_id": asset["asset_id"],
                "vin": vin,
                "error": f"{type(error).__name__}: {error}"[:300],
            })
            try:
                await exceptions_repo.record_exception(
                    run_id=run_id,
                    stage="vermeer_faults",
                    error=error,
                    context={"asset_id": asset["asset_id"], "vin": vin},
                    payload_snippet=client.last_payload_snippet,
                )
            except Exception:  # noqa: BLE001 - never mask the fetch error
                log.exception("could not record fault-fetch exception for %s", vin)
    return stored, errors
