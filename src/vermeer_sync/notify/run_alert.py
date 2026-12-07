"""Email alert for every sync run; records its own outcome and never raises."""

from datetime import datetime, timezone
from typing import Any

from vermeer_sync.config import get_settings
from vermeer_sync.db import assets as assets_repo
from vermeer_sync.db import exceptions as exceptions_repo
from vermeer_sync.db import gaps as gaps_repo
from vermeer_sync.db import sync_runs
from vermeer_sync.logging_setup import get_logger
from vermeer_sync.notify.agentmail import send_email
from vermeer_sync.redaction import redact_text

log = get_logger(__name__)


def _message(run: dict, exceptions: list[dict], extra: dict) -> tuple[str, str]:
    """Build the subject and plain-text body for one run."""
    status = run.get("status", "unknown")
    subject = (
        f"vermeer-sync {status}: {run.get('asset_count', 0)} assets, "
        f"{extra.get('fault_codes_stored', 0)} fault codes"
    )
    lines = [
        f"run_id: {run.get('run_id')}",
        f"status: {status}{' (dry run)' if run.get('dry_run') else ''}",
        f"started: {run.get('started_at')} UTC",
        f"assets: {run.get('asset_count', 0)} fetched / {run.get('upserted_count', 0)} written",
        f"not reporting: {extra.get('not_reporting', '?')}",
        f"assets with data gaps: {extra.get('assets_with_data_gaps', '?')}",
        f"fault codes stored: {extra.get('fault_codes_stored', 0)}",
    ]
    if run.get("error_summary"):
        lines.append(f"error: {run['error_summary']}")
    fault_errors = extra.get("fault_errors") or []
    if fault_errors:
        lines.append(f"fault fetch errors ({len(fault_errors)}):")
        lines.extend(f"- {e.get('vin')}: {e.get('error')}" for e in fault_errors[:10])
    if exceptions:
        lines.append(f"exceptions ({len(exceptions)}):")
        lines.extend(f"- [{e.get('stage')}] {e.get('message')}" for e in exceptions[:10])
    else:
        lines.append("exceptions: none")
    return subject, "\n".join(lines)


async def alert_for_run(run_id: str, extra: dict[str, Any] | None = None) -> dict:
    """Email one run summary; record sent/failed/skipped on the run document."""
    settings = get_settings()
    outcome: dict[str, Any] = {
        "to": settings.alert_email_to,
        "at": datetime.now(timezone.utc),
    }
    try:
        if not settings.agentmail_api_key or not settings.agentmail_inbox_id:
            outcome["status"] = "skipped"
            outcome["error"] = "AgentMail not configured"
        else:
            run = await sync_runs.get_run(run_id) or {}
            exceptions = await exceptions_repo.list_for_run(run_id)
            extra = dict(extra or {})
            extra.setdefault("not_reporting", await assets_repo.count_not_reporting_assets())
            extra.setdefault("assets_with_data_gaps", await gaps_repo.count_gap_assets())
            subject, text = _message(run, exceptions, extra)
            await send_email(subject, text, settings.alert_email_to)
            outcome["status"] = "sent"
    except Exception as error:  # noqa: BLE001 - alerts must never break sync
        outcome["status"] = "failed"
        outcome["error"] = redact_text(f"{type(error).__name__}: {error}")[:300]
    log.info("run alert %s: %s", run_id, outcome["status"])
    try:
        await sync_runs.set_alert(run_id, outcome)
    except Exception:  # noqa: BLE001 - outcome recording is best-effort
        log.exception("could not record alert outcome for run %s", run_id)
    return outcome
