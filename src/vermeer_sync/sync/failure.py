"""Classify sync failures and record them without masking the original error."""

import httpx
from pymongo.errors import PyMongoError

from vermeer_sync.db import exceptions as exceptions_repo
from vermeer_sync.db import sync_runs
from vermeer_sync.logging_setup import get_logger
from vermeer_sync.vermeer.auth import VermeerAuthError

logger = get_logger(__name__)


def classify(error: BaseException) -> str:
    """Classify a failure into a coarse stage for the exceptions collection."""
    if isinstance(error, VermeerAuthError):
        return "vermeer_auth"
    if isinstance(error, httpx.HTTPStatusError):
        return "vermeer_http"
    if isinstance(error, httpx.HTTPError):
        return "vermeer_transport"
    if isinstance(error, PyMongoError):
        return "mongo"
    return "sync"


async def record_failure(
    *,
    run_id: str,
    error: BaseException,
    trigger: str,
    telemetry_only: bool,
    dry_run: bool,
    payload_snippet: str | None,
) -> str:
    """Best-effort exception and run update; return the error summary."""
    summary = f"{type(error).__name__}: {error}"[:500]
    if not run_id:
        return summary
    try:
        await exceptions_repo.record_exception(
            run_id=run_id,
            stage=classify(error),
            error=error,
            context={
                "trigger": trigger,
                "telemetry_only": telemetry_only,
                "dry_run": dry_run,
            },
            payload_snippet=payload_snippet,
        )
    except Exception:  # noqa: BLE001 - never mask the original failure
        logger.exception("could not record exception for run %s", run_id)
    try:
        await sync_runs.finish_run(
            run_id, "failed", error_summary=summary, dry_run=dry_run
        )
    except Exception:  # noqa: BLE001 - never mask the original failure
        logger.exception("could not finish failed run %s", run_id)
    return summary
