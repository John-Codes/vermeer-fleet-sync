"""Once-a-day fleet summary: current state plus the last 24 hours of runs."""

from typing import Any

from vermeer_sync.config import get_settings
from vermeer_sync.db import assets as assets_repo
from vermeer_sync.db import exceptions as exceptions_repo
from vermeer_sync.db import fault_codes as fault_repo
from vermeer_sync.db import gaps as gaps_repo
from vermeer_sync.db import sync_runs
from vermeer_sync.notify.agentmail import send_email
from vermeer_sync.notify.report import compose


async def build_report() -> dict[str, Any]:
    """Collect the daily report data from MongoDB (JSON-friendly)."""
    runs = await sync_runs.list_since(24)
    exceptions = await exceptions_repo.list_since(24)
    gap_assets = await gaps_repo.list_gap_assets(limit=200)
    reasons: dict[str, int] = {}
    for asset in gap_assets:
        for reason in (asset.get("data_gaps") or {}).values():
            reasons[reason] = reasons.get(reason, 0) + 1
    return {
        "assets": await assets_repo.count_assets(),
        "telemetry_assets": await assets_repo.count_telemetry_assets(),
        "not_reporting": await assets_repo.count_not_reporting_assets(),
        "fault_codes": await fault_repo.count_fault_codes(),
        "assets_with_faults": await fault_repo.count_assets_with_faults(),
        "gap_reason_counts": reasons,
        "runs_24h": len(runs),
        "failed_runs_24h": sum(1 for r in runs if r.get("status") == "failed"),
        "exceptions_24h": len(exceptions),
        "runs": runs,
        "exceptions": exceptions,
        "gap_assets": gap_assets,
        "faults": await fault_repo.search_faults(None, 100),
    }


def _sections(data: dict) -> list[tuple[str, list[str]]]:
    """Full-report sections: runs, exceptions, gaps, faults."""
    return [
        ("Runs (24h)", [
            f"{r.get('started_at')} {r.get('status')} assets={r.get('asset_count')} "
            f"alert={(r.get('alert') or {}).get('status', '-')}"
            for r in data["runs"]
        ]),
        ("Exceptions (24h)", [
            f"[{e.get('stage')}] {e.get('message')}" for e in data["exceptions"]
        ]),
        ("Data gaps by asset", [
            f"{a.get('name') or a.get('asset_id')}: "
            + ", ".join(f"{k}={v}" for k, v in (a.get("data_gaps") or {}).items())
            for a in data["gap_assets"]
        ]),
        ("Active fault codes", [
            f"{f.get('asset_name')} {f.get('code_identifier')} {f.get('severity')}: "
            f"{f.get('description') or 'null (not provided by API)'}"
            for f in data["faults"]
        ]),
    ]


async def send_daily_report() -> dict:
    """Compose and send the daily summary email; return the outcome."""
    settings = get_settings()
    data = await build_report()
    summary = [
        f"assets: {data['assets']} | telemetry: {data['telemetry_assets']} | "
        f"not reporting: {data['not_reporting']}",
        f"fault codes: {data['fault_codes']} on {data['assets_with_faults']} assets",
        f"runs (24h): {data['runs_24h']} ({data['failed_runs_24h']} failed) | "
        f"exceptions: {data['exceptions_24h']}",
        f"gap fields by reason: {data['gap_reason_counts']}",
    ]
    subject = (
        f"vermeer-sync daily: {data['assets']} assets, "
        f"{data['failed_runs_24h']} failed runs, {data['exceptions_24h']} exceptions"
    )
    await send_email(subject, compose(summary, _sections(data)), settings.alert_email_to)
    return {"ok": True, "to": settings.alert_email_to, "subject": subject}
