"""Sync orchestration: fetch Vermeer, normalize, upsert, record the run."""

import logging
from dataclasses import asdict, dataclass, field

from vermeer_sync.config import get_settings
from vermeer_sync.db import assets as assets_repo
from vermeer_sync.db import sync_runs
from vermeer_sync.db.mongo import ensure_indexes
from vermeer_sync.logging_setup import get_logger
from vermeer_sync.notify.run_alert import alert_for_run
from vermeer_sync.sync.failure import record_failure
from vermeer_sync.sync.faults import sync_faults_for_assets
from vermeer_sync.sync.normalize import normalize_asset
from vermeer_sync.sync.warnings import WarningCollector
from vermeer_sync.vermeer.client import VermeerClient


@dataclass
class SyncResult:
    """Outcome of one sync attempt, including the failed case."""

    run_id: str
    status: str
    asset_count: int
    upserted_count: int
    error: str | None = None
    dry_run: bool = False
    fault_codes_stored: int = 0
    fault_errors: list = field(default_factory=list)
    warnings: list = field(default_factory=list)

    def as_dict(self) -> dict[str, object]:
        """Return the result as a JSON-serializable dict."""
        return asdict(self)


async def run_sync(
    trigger: str = "cli", telemetry_only: bool = False, dry_run: bool = False
) -> SyncResult:
    """Pull the Vermeer fleet, upsert assets, and always finish a sync run."""
    settings = get_settings()
    log = get_logger(__name__)
    run_id = ""
    client: VermeerClient | None = None
    collector = WarningCollector()
    logging.getLogger().addHandler(collector)
    try:
        await ensure_indexes()
        run_id = await sync_runs.start_run(trigger)
        fault_codes_stored = 0
        fault_errors: list = []
        async with VermeerClient(settings) as client:
            documents = []
            async for item in client.iter_assets(telemetry_only=telemetry_only):
                document = normalize_asset(
                    item,
                    store_owner_pii=settings.store_owner_pii,
                    store_raw_payload=settings.store_raw_payload,
                )
                if document:
                    documents.append(document)
            if not dry_run:
                fault_codes_stored, fault_errors = await sync_faults_for_assets(
                    client, documents, run_id
                )
        written = 0 if dry_run else await assets_repo.upsert_assets(documents)
        await sync_runs.finish_run(
            run_id,
            "success",
            asset_count=len(documents),
            upserted_count=written,
            dry_run=dry_run,
        )
        log.info(
            "sync succeeded: %s assets, %s written, %s fault codes, %s fault errors",
            len(documents), written, fault_codes_stored, len(fault_errors),
        )
        await sync_runs.set_warnings(run_id, collector.messages)
        await alert_for_run(
            run_id,
            {"fault_codes_stored": fault_codes_stored, "fault_errors": fault_errors},
        )
        return SyncResult(
            run_id, "success", len(documents), written,
            dry_run=dry_run, fault_codes_stored=fault_codes_stored,
            fault_errors=fault_errors, warnings=collector.messages,
        )
    except Exception as error:  # noqa: BLE001 - every failure must be recorded
        summary = await record_failure(
            run_id=run_id,
            error=error,
            trigger=trigger,
            telemetry_only=telemetry_only,
            dry_run=dry_run,
            payload_snippet=client.last_payload_snippet if client else None,
        )
        log.error("sync failed: %s", summary, exc_info=True)
        try:
            await sync_runs.set_warnings(run_id, collector.messages)
        except Exception:  # noqa: BLE001 - never mask the original failure
            log.exception("could not record warnings for run %s", run_id)
        await alert_for_run(run_id)
        return SyncResult(
            run_id, "failed", 0, 0, error=summary, dry_run=dry_run,
            warnings=collector.messages,
        )
    finally:
        logging.getLogger().removeHandler(collector)
