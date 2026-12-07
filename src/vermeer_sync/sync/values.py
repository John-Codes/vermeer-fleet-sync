"""Scalar parsing and payload cleaning used by asset normalization."""

import copy
from datetime import datetime, timezone
from typing import Any


def parse_datetime(value: Any) -> datetime | None:
    """Parse an API timestamp into an aware UTC datetime, or None."""
    if not isinstance(value, str) or not value.strip() or value.startswith("0001-01-01"):
        return None
    text = value.strip().replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def to_float(value: Any) -> float | None:
    """Convert a numeric API value to float, or None when not numeric."""
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _pick(source: dict[str, Any], *keys: str) -> Any:
    """Return the first present non-None value for the given keys."""
    for key in keys:
        value = source.get(key)
        if value is not None:
            return value
    return None


def normalize_location(measurements: dict[str, Any]) -> dict[str, Any] | None:
    """Extract a normalized location from measurements, or None when missing."""
    location = measurements.get("location") or {}
    drills = measurements.get("productivityDrills") or {}
    lat = to_float(_pick(location, "Latitude", "latitude"))
    lon = to_float(_pick(location, "Longitude", "longitude"))
    source = "location"
    if lat is None or lon is None:
        lat = to_float(_pick(drills, "latitude", "Latitude"))
        lon = to_float(_pick(drills, "longitude", "Longitude"))
        source = "productivityDrills"
    if lat is None or lon is None:
        return None
    report_at = _pick(location, "reportDatetime", "ReportDatetime")
    report_name = _pick(location, "reportName", "ReportName")
    if source == "productivityDrills":
        report_at = report_at or _pick(drills, "reportDatetime", "ReportDatetime")
    return {
        "latitude": lat,
        "longitude": lon,
        "altitude": to_float(_pick(location, "Altitude", "altitude")),
        "at": parse_datetime(report_at),
        "report_name": report_name,
        "source": source,
    }


def strip_owner_pii(item: dict[str, Any]) -> dict[str, Any]:
    """Return a deep copy of the payload without the ownership block."""
    clean = copy.deepcopy(item)
    clean.pop("ownership", None)
    return clean
