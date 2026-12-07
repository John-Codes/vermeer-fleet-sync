"""Tool implementations the agent can call, backed by the repositories."""

import json
from typing import Any

from vermeer_sync.config import get_settings
from vermeer_sync.db import assets as assets_repo
from vermeer_sync.db import exceptions as exceptions_repo
from vermeer_sync.db import sync_runs
from vermeer_sync.sync.runner import run_sync

MAX_TEXT = 4000


def _json(value: Any, limit: int = MAX_TEXT) -> str:
    """Serialize a tool result to JSON and truncate it for the model."""
    return json.dumps(value, default=str)[:limit]


async def _sync_status() -> str:
    """Collect run, asset, and exception counts."""
    settings = get_settings()
    return _json(
        {
            "database": settings.mongo_db,
            "latest_run": await sync_runs.latest_run(),
            "asset_count": await assets_repo.count_assets(),
            "telemetry_asset_count": await assets_repo.count_telemetry_assets(),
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
            return _json(await assets_repo.search_assets(query, limit))
        if name == "get_asset_by_id":
            asset = await assets_repo.get_asset(str(arguments.get("asset_id", "")))
            return _json(asset or {"error": "asset not found"})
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
