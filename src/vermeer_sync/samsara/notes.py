"""Compact asset notes (Samsara limit: 255 chars): state, faults, gaps."""

from typing import Any


def build_notes(asset: dict[str, Any], faults: list[dict[str, Any]]) -> str:
    """Keep faults and nulls visible in Samsara within the 255-char limit."""
    hours = asset.get("engine_hours")
    parts = [
        "Vermeer live bridge.",
        f"Report: {str(asset.get('last_report_at') or 'null')[:16]}.",
        f"Reporting: {'no' if asset.get('not_reporting') else 'yes'}.",
        f"Hours: {hours if hours is not None else 'null'}.",
    ]
    if faults:
        codes = ",".join(str(f.get("code_identifier")) for f in faults[:4])
        more = f"+{len(faults) - 4}" if len(faults) > 4 else ""
        parts.append(f"Faults({len(faults)}): {codes}{more}.")
    else:
        parts.append("Faults: none.")
    gaps = asset.get("data_gaps") or {}
    if gaps:
        reasons = sorted(set(gaps.values()))
        parts.append(f"Gaps: {','.join(gaps)} ({'/'.join(reasons)}).")
    parts.append("Detail: vermeer-sync.")
    return " ".join(parts)[:250]
