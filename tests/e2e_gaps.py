"""E2E: null fields are stored with reasons and listed by the gaps command."""

import json


def test_null_fields_have_reasons(run_cli, mongo_db):
    """A non-telemetry asset explains its null hours as no_telemetry."""
    assert run_cli("sync", "--json").returncode == 0
    document = mongo_db.assets.find_one({"has_telemetry": False})
    assert document is not None
    gaps = document.get("data_gaps") or {}
    assert gaps.get("engine_hours") == "no_telemetry"
    assert gaps.get("location") == "no_telemetry"


def test_gaps_command_lists_nulls(run_cli, mongo_db):
    """`gaps --json` returns the stored gap documents with reasons."""
    assert run_cli("sync", "--json").returncode == 0
    result = run_cli("gaps", "--json", "--limit", "200")
    assert result.returncode == 0, result.stderr
    rows = json.loads(result.stdout)
    assert rows
    assert all(row.get("data_gaps") for row in rows)
    expected = mongo_db.assets.count_documents(
        {"data_gaps": {"$exists": True, "$ne": {}}}
    )
    assert len(rows) == min(expected, 200)


def test_gaps_filter_by_asset(run_cli, mongo_db):
    """`gaps --asset-id` returns only that asset."""
    assert run_cli("sync", "--json").returncode == 0
    document = mongo_db.assets.find_one(
        {"data_gaps": {"$exists": True, "$ne": {}}}
    )
    result = run_cli("gaps", "--asset-id", document["asset_id"], "--json")
    assert result.returncode == 0, result.stderr
    rows = json.loads(result.stdout)
    assert len(rows) == 1
    assert rows[0]["asset_id"] == document["asset_id"]
