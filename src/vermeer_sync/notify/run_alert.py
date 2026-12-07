"""Immediate email only when a sync run has errors; outcome always recorded."""

from datetime import datetime, timezone
from typing import Any

from vermeer_sync.config import get_settings
from vermeer_sync.db import exceptions as exceptions_repo
from vermeer_sync.db import sync_runs
from vermeer_sync.logging_setup import get_logger
from vermeer_sync.notify.agentmail import send_email
from vermeer_sync.notify.report import compose
from vermeer_sync.redaction import redact_text

log = get_logger(__name__)


def _error_body(run: dict, exceptions: list[dict], extra: dict) -> tuple[str, str]:
    """Subject and summary-top/full-report body for an error run."""
    headline = run.get("error_summary") or (
        exceptions[0]["message"] if exceptions else "unknown error"
    )
    subject = f"vermeer-sync ERROR: {headline}"[:150]
    summary = [
        f"status: {run.get('status')}",
        f"headline: {headline}",
        f"assets: {run.get('asset_count', 0)} fetched / {run.get('upserted_count', 0)} written",
        f"exceptions: {len(exceptions)}",
        f"fault codes stored: {extra.get('fault_codes_stored', 0)}",
    ]
    sections = [
        ("Run", [f"run_id: {run.get('run_id')}", f"started: {run.get('started_at')} UTC"]),
        ("Exceptions", [f"[{e.get('stage')}] {e.get('message')}" for e in exceptions]),
        ("Fault fetch errors", [
            f"{e.get('vin')}: {e.get('error')}" for e in extra.get("fault_errors") or []
        ]),
        ("Warnings", list(run.get("warnings") or [])),
    ]
    return subject, compose(summary, sections)


async def alert_for_run(run_id: str, extra: dict[str, Any] | None = None) -> dict:
    """Email only on errors; record sent/failed/skipped (+reason) on the run."""
    settings = get_settings()
    outcome: dict[str, Any] = {
        "to": settings.alert_email_to,
        "at": datetime.now(timezone.utc),
    }
    try:
        run = await sync_runs.get_run(run_id) or {}
        exceptions = await exceptions_repo.list_for_run(run_id)
        has_error = run.get("status") == "failed" or bool(exceptions)
        if not settings.agentmail_api_key or not settings.agentmail_inbox_id:
            outcome.update(status="skipped", reason="AgentMail not configured")
        elif not has_error:
            outcome.update(status="skipped", reason="no errors")
        else:
            subject, text = _error_body(run, exceptions, extra or {})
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
