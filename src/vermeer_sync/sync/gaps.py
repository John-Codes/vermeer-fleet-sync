"""Explain null measurement fields so gaps are visible, not silent."""

from datetime import datetime, timedelta, timezone
from typing import Any

GAP_FIELDS = (
    "engine_hours",
    "idle_hours",
    "working_hours",
    "fuel_used",
    "fuel_remaining_pct",
    "location",
    "last_report_at",
)
STALE_AFTER = timedelta(days=7)


def _reason(document: dict[str, Any]) -> str:
    """One reason per asset: no telemetry, stale reports, or API omission."""
    if not document.get("has_telemetry"):
        return "no_telemetry"
    last = document.get("last_report_at")
    stale = last is not None and datetime.now(timezone.utc) - last > STALE_AFTER
    if document.get("not_reporting") or stale:
        return "stale_report"
    return "not_provided_by_api"


def compute_data_gaps(document: dict[str, Any]) -> dict[str, str]:
    """Map each null measurement field to the reason it is null."""
    reason = _reason(document)
    return {name: reason for name in GAP_FIELDS if document.get(name) is None}
