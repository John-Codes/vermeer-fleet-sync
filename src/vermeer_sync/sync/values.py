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


def strip_owner_pii(item: dict[str, Any]) -> dict[str, Any]:
    """Return a deep copy of the payload without the ownership block."""
    clean = copy.deepcopy(item)
    clean.pop("ownership", None)
    return clean
