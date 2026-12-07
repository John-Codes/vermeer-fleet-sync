"""E2E: sync persists real fault codes and the faults command queries them."""

import json

BAD_BASE = "https://webapi.vermeer.com/telematics-does-not-exist"


def test_sync_stores_fault_codes(run_cli, mongo_db):
    """A real sync stores fault codes for assets with active faults."""
    result = run_cli("sync", "--json")
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["fault_codes_stored"] >= 1
    assert mongo_db.fault_codes.count_documents({}) == payload["fault_codes_stored"]
    document = mongo_db.fault_codes.find_one()
    assert document["code_identifier"] and document["severity"]
    assert document["last_seen_at"] and document["synced_at"]
    asset = mongo_db.assets.find_one({"asset_id": document["asset_id"]})
    assert asset["fault_count"] >= 1


def test_assets_without_faults_have_no_stored_codes(run_cli, mongo_db):
    """An asset with fault_count 0 has no fault-code documents."""
    assert run_cli("sync", "--json").returncode == 0
    asset = mongo_db.assets.find_one({"fault_count": 0})
    assert asset is not None
    assert mongo_db.fault_codes.count_documents({"asset_id": asset["asset_id"]}) == 0


def test_faults_command_filters_by_asset(run_cli, mongo_db):
    """`faults --asset-id` returns only that asset's codes."""
    assert run_cli("sync", "--json").returncode == 0
    document = mongo_db.fault_codes.find_one()
    result = run_cli("faults", "--asset-id", document["asset_id"], "--json")
    assert result.returncode == 0, result.stderr
    rows = json.loads(result.stdout)
    assert rows
    assert all(row["asset_id"] == document["asset_id"] for row in rows)


def test_faults_search_without_match_returns_empty(run_cli):
    """An impossible fault query returns an empty list, not an error."""
    result = run_cli("faults", "zzz-no-such-fault-zzz", "--json")
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == []


def test_fault_fetch_failure_is_recorded(run_cli, mongo_db, monkeypatch):
    """A real 404 during fault fetch is returned and persisted, not swallowed."""
    assert run_cli("sync", "--json").returncode == 0
    asset = mongo_db.assets.find_one(
        {"has_telemetry": True, "fault_count": {"$gt": 0}}
    )
    assert asset is not None
    import asyncio

    from vermeer_sync.config import get_settings
    from vermeer_sync.db.mongo import close_client
    from vermeer_sync.sync.faults import sync_faults_for_assets
    from vermeer_sync.vermeer.client import VermeerClient

    monkeypatch.setenv("MONGO_DB", "vermeer_sync_test")
    monkeypatch.setenv("VERMEER_API_BASE", BAD_BASE)
    get_settings.cache_clear()

    async def fetch():
        async with VermeerClient() as client:
            result = await sync_faults_for_assets(client, [asset], "fault-error-test")
        close_client()
        return result

    try:
        stored, errors = asyncio.run(fetch())
    finally:
        get_settings.cache_clear()
    assert stored == 0
    assert errors and errors[0]["vin"] == asset["vin"]
    exception = mongo_db.exceptions.find_one({"run_id": "fault-error-test"})
    assert exception is not None
    assert exception["stage"] == "vermeer_faults"
    assert exception["context"]["vin"] == asset["vin"]
