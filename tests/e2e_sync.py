"""E2E: a real Vermeer pull writes assets and a finished sync run."""

import json


def test_sync_returns_success_and_counts(run_cli, mongo_db):
    """A real sync reports counts that match MongoDB."""
    before = mongo_db.sync_runs.count_documents({})
    result = run_cli("sync", "--json")
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["status"] == "success"
    assert payload["asset_count"] >= 1
    assert payload["upserted_count"] >= 1
    run = mongo_db.sync_runs.find_one({"run_id": payload["run_id"]})
    assert run["status"] == "success"
    assert run["asset_count"] == payload["asset_count"]
    assert mongo_db.sync_runs.count_documents({}) == before + 1


def test_assets_are_persisted_and_normalized(run_cli, mongo_db):
    """Stored assets carry normalized fields and strip owner PII from raw."""
    assert run_cli("sync", "--json").returncode == 0
    document = mongo_db.assets.find_one({"has_telemetry": True})
    assert document is not None
    assert document["asset_id"]
    assert document["schema_version"] == 1
    assert document["first_seen_at"] and document["last_synced_at"]
    assert document["raw"] and "ownership" not in document["raw"]


def test_dry_run_does_not_change_asset_count(run_cli, mongo_db):
    """A dry run records a run but writes no assets."""
    assert run_cli("sync", "--json").returncode == 0
    before = mongo_db.assets.count_documents({})
    result = run_cli("sync", "--dry-run", "--json")
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["dry_run"] is True
    assert payload["upserted_count"] == 0
    assert mongo_db.assets.count_documents({}) == before
