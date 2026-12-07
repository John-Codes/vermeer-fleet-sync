"""E2E: sync persists real fault codes and the faults command queries them."""

import json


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
