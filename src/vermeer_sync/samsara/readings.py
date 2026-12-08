"""Build ingestible reading datapoints from a stored Vermeer asset."""

from datetime import datetime, timezone
from typing import Any

from vermeer_sync.sync.values import parse_datetime


def _rfc3339(value: Any) -> str | None:
    if not isinstance(value, datetime):
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _raw_ts(asset: dict, block: str) -> Any:
    measurements = (asset.get("raw") or {}).get("equipmentMeasurements") or {}
    node = measurements.get(block) or {}
    return parse_datetime(node.get("reportDatetime") or node.get("ReportDatetime"))


def build_readings(
    asset: dict[str, Any], samsara_asset_id: str, last: dict[str, Any]
) -> list[dict[str, Any]]:
    """Datapoints newer than the last ingested value per series.

    engineHours is seconds in Samsara; gps speed stays 0.0 until Vermeer
    velocity units are confirmed.
    """
    points: list[dict[str, Any]] = []

    def add(series: str, value: Any, happened: Any) -> None:
        timestamp = _rfc3339(happened)
        if timestamp is None or timestamp <= str(last.get(series) or ""):
            return
        points.append({
            "entityType": "asset",
            "entityId": samsara_asset_id,
            "readingId": series,
            "happenedAtTime": timestamp,
            "value": value,
        })

    hours = asset.get("engine_hours")
    if hours is not None:
        add("engineHours", hours * 3600, _raw_ts(asset, "operatingHours") or asset.get("last_report_at"))
    location = asset.get("location") or {}
    if location.get("latitude") is not None and location.get("longitude") is not None:
        add("gps", {"latitude": location["latitude"], "longitude": location["longitude"], "speed": 0.0}, location.get("at"))
    running = asset.get("engine_running")
    if running is not None:
        add("engineState", "running" if running else "off", _raw_ts(asset, "engineStatus") or asset.get("last_report_at"))
    fuel = asset.get("fuel_remaining_pct")
    if fuel is not None:
        add("fuelLevelPerc", fuel, _raw_ts(asset, "fuelRemaining") or asset.get("last_report_at"))
    return points
