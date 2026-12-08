"""Execute the bridge push: additive writes to our own branded assets only."""

from typing import Any

from vermeer_sync.db import exceptions as exceptions_repo
from vermeer_sync.db import fault_codes as fault_repo
from vermeer_sync.db import samsara_links as links_repo
from vermeer_sync.db import sync_runs
from vermeer_sync.db.mongo import ensure_indexes
from vermeer_sync.logging_setup import get_logger
from vermeer_sync.notify.run_alert import alert_for_run
from vermeer_sync.samsara.bridge import BRAND_TAG, brand_name, build_plan, create_payload
from vermeer_sync.samsara.client import SamsaraClient
from vermeer_sync.samsara.ingest import ReadingsNotLicensed, ingest_readings
from vermeer_sync.samsara.notes import build_notes
from vermeer_sync.sync.failure import record_failure

log = get_logger(__name__)


async def ensure_tag(client: SamsaraClient) -> str:
    for tag in await client.list_tags():
        if tag.get("name") == BRAND_TAG:
            return tag["id"]
    return (await client.create_tag(BRAND_TAG))["id"]


async def run_push(*, limit: int | None = None, asset_id: str | None = None) -> dict[str, Any]:
    """Create/update branded assets and ingest readings; audit every run."""
    run_id = await sync_runs.start_run("samsara_bridge")
    counts = {"created": 0, "updated": 0, "readings": 0, "skipped": 0}
    license_error: str | None = None
    try:
        await ensure_indexes()
        async with SamsaraClient() as client:
            plan = await build_plan(client)
            creates, updates = plan["creates"], plan["updates"]
            if asset_id:
                creates = [v for v in creates if v["asset_id"] == asset_id]
                updates = [u for u in updates if u["vermeer"]["asset_id"] == asset_id]
            if limit:
                creates = creates[:limit]
            tag_id: str | None = None
            for asset in creates:
                if tag_id is None:
                    tag_id = await ensure_tag(client)
                faults = await fault_repo.list_faults_for_asset(asset["asset_id"], 20)
                created = await client.create_asset(
                    create_payload(asset, tag_id, build_notes(asset, faults))
                )
                await links_repo.upsert_link(asset["asset_id"], created["id"])
                counts["created"] += 1
                if license_error is None:
                    try:
                        counts["readings"] += await ingest_readings(client, asset, created["id"], None)
                    except ReadingsNotLicensed as error:
                        license_error = str(error)
            for update in updates:
                asset, link = update["vermeer"], update["link"]
                current = await client.get_asset(link["samsara_asset_id"])
                marker = ((current or {}).get("externalIds") or {}).get("vermeerAssetId")
                if not current or marker != asset["asset_id"]:
                    counts["skipped"] += 1
                    await exceptions_repo.record_exception(
                        run_id=run_id, stage="samsara_safety",
                        error=RuntimeError("link target missing our vermeerAssetId marker; update refused"),
                        context={"vermeer_asset_id": asset["asset_id"]},
                    )
                    continue
                if tag_id is None:
                    tag_id = await ensure_tag(client)
                faults = await fault_repo.list_faults_for_asset(asset["asset_id"], 20)
                await client.update_asset(link["samsara_asset_id"], {
                    "name": brand_name(asset),
                    "notes": build_notes(asset, faults),
                    "tagIds": [tag_id],
                })
                counts["updated"] += 1
                if license_error is None:
                    try:
                        counts["readings"] += await ingest_readings(client, asset, link["samsara_asset_id"], link)
                    except ReadingsNotLicensed as error:
                        license_error = str(error)
        await sync_runs.finish_run(
            run_id, "success",
            asset_count=counts["created"] + counts["updated"],
            upserted_count=counts["created"],
        )
        if license_error:
            await exceptions_repo.record_exception(
                run_id=run_id, stage="samsara_readings_license",
                error=ReadingsNotLicensed(license_error),
                context={"note": "assets/notes updated; telemetry ingestion blocked by org license"},
            )
        log.info("samsara push succeeded: %s", counts)
        await alert_for_run(run_id, {"bridge_counts": counts})
        result = {"run_id": run_id, "status": "success", **counts}
        if license_error:
            result["readings_license"] = license_error
        return result
    except Exception as error:  # noqa: BLE001 - every failure must be recorded
        summary = await record_failure(
            run_id=run_id, error=error, trigger="samsara_bridge",
            telemetry_only=False, dry_run=False, payload_snippet=None,
        )
        log.error("samsara push failed: %s", summary)
        await alert_for_run(run_id)
        return {"run_id": run_id, "status": "failed", "error": summary, **counts}
