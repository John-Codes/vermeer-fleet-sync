"""Tool implementations the agent can call, backed by the repositories."""

import json
from typing import Any

from vermeer_sync.config import get_settings
from vermeer_sync.db import assets as assets_repo
from vermeer_sync.db import exceptions as exceptions_repo
from vermeer_sync.db import fault_codes as fault_repo
from vermeer_sync.db import gaps as gaps_repo
from vermeer_sync.db import samsara_links
from vermeer_sync.db import sync_runs
from vermeer_sync.sync.runner import run_sync

MAX_TEXT = 4000


def _json(value: Any, limit: int = MAX_TEXT) -> str:
    """Serialize a tool result to JSON and truncate it for the model."""
    return json.dumps(value, default=str)[:limit]


async def _sync_status() -> str:
    """Collect run, asset, fault, and exception counts."""
    settings = get_settings()
    return _json(
        {
            "database": settings.mongo_db,
            "latest_run": await sync_runs.latest_run(),
            "asset_count": await assets_repo.count_assets(),
            "telemetry_asset_count": await assets_repo.count_telemetry_assets(),
            "not_reporting_asset_count": await assets_repo.count_not_reporting_assets(),
            "fault_code_count": await fault_repo.count_fault_codes(),
            "assets_with_faults": await fault_repo.count_assets_with_faults(),
            "assets_with_data_gaps": await gaps_repo.count_gap_assets(),
            "exceptions_last_24h": await exceptions_repo.count_since(24),
        }
    )


async def dispatch(
    name: str, arguments: dict[str, Any], *, allow_writes: bool = False
) -> str:
    """Run one tool by name and return a JSON string for the model."""
    try:
        if name == "get_sync_status":
            return await _sync_status()
        if name == "list_recent_exceptions":
            limit = int(arguments.get("limit") or 5)
            return _json(await exceptions_repo.list_recent_exceptions(limit))
        if name == "search_assets":
            query = arguments.get("query")
            limit = int(arguments.get("limit") or 20)
            not_reporting = arguments.get("not_reporting")
            return _json(
                await assets_repo.search_assets(query, limit, not_reporting)
            )
        if name == "get_asset_by_id":
            asset = await assets_repo.get_asset(str(arguments.get("asset_id", "")))
            return _json(asset or {"error": "asset not found"})
        if name == "list_fault_codes":
            query = arguments.get("query")
            asset_id = arguments.get("asset_id")
            limit = int(arguments.get("limit") or 50)
            if asset_id:
                return _json(await fault_repo.list_faults_for_asset(str(asset_id), limit))
            return _json(await fault_repo.search_faults(query, limit))
        if name == "list_data_gaps":
            asset_id = arguments.get("asset_id")
            limit = int(arguments.get("limit") or 100)
            return _json(await gaps_repo.list_gap_assets(asset_id, limit))
        if name == "get_samsara_status":
            return _json({
                "linked_assets": await samsara_links.count_links(),
                "last_bridge_run": await sync_runs.latest_run("samsara_bridge"),
            })
        if name == "trigger_sync":
            if not allow_writes:
                return _json({"error": "trigger_sync requires --allow-writes"})
            return _json((await run_sync(trigger="agent")).as_dict())
        if name == "explain_last_exception":
            latest = await exceptions_repo.latest_exception()
            return _json(latest or {"error": "no exceptions recorded"}, limit=6000)
        return _json({"error": f"unknown tool: {name}"})
    except Exception as error:  # noqa: BLE001 - surface tool failures to the model
        return _json({"error": f"{type(error).__name__}: {error}"})
