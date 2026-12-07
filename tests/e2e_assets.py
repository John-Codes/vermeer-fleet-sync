"""E2E: the assets command lists and searches real stored assets."""

import json


def test_assets_list_returns_normalized_fields(run_cli):
    """`assets --json` returns stored assets with identity fields."""
    assert run_cli("sync", "--json").returncode == 0
    result = run_cli("assets", "--json", "--limit", "5")
    assert result.returncode == 0, result.stderr
    assets = json.loads(result.stdout)
    assert 1 <= len(assets) <= 5
    first = assets[0]
    assert first["asset_id"]
    assert "name" in first and "vin" in first and "serial_no" in first


def test_assets_search_matches_serial(run_cli, mongo_db):
    """Searching for a real serial number returns that asset."""
    assert run_cli("sync", "--json").returncode == 0
    document = mongo_db.assets.find_one({"serial_no": {"$ne": None}})
    assert document is not None
    result = run_cli("assets", document["serial_no"], "--json", "--limit", "10")
    assert result.returncode == 0, result.stderr
    asset_ids = [asset["asset_id"] for asset in json.loads(result.stdout)]
    assert document["asset_id"] in asset_ids


def test_assets_search_without_match_returns_empty(run_cli):
    """An impossible query returns an empty list, not an error."""
    result = run_cli("assets", "zzz-no-such-asset-zzz", "--json")
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == []
