"""E2E: deterministic tools CLI against the real test database and APIs."""

import json

import pytest

NAMES = [
    "get_sync_status", "list_recent_exceptions", "search_assets",
    "get_asset_by_id", "list_fault_codes", "list_data_gaps",
    "get_samsara_status", "trigger_sync", "explain_last_exception",
]


def call(run_cli, name, args=None, *extra):
    result = run_cli("tools", "call", name, "--args", json.dumps(args or {}), *extra)
    return result, json.loads(result.stdout)


@pytest.fixture(scope="module", autouse=True)
def synced(run_cli):
    assert run_cli("sync", "--json").returncode == 0


def test_tools_list_catalog(run_cli):
    result = run_cli("tools", "list")
    assert result.returncode == 0, result.stderr
    catalog = json.loads(result.stdout)
    assert [t["function"]["name"] for t in catalog] == NAMES
    assert all(t["function"]["description"] for t in catalog)


def test_status_and_full_search(run_cli):
    result, status = call(run_cli, "get_sync_status")
    assert result.returncode == 0, result.stderr
    assert status["database"].endswith("_test")
    assert status["latest_run"]["status"] == "success"
    search, assets = call(run_cli, "search_assets", {"query": "", "limit": 50})
    assert search.returncode == 0
    assert status["asset_count"] == len(assets) > 0
    assert len(search.stdout) > 4000  # full JSON, no model-context truncation


def test_asset_roundtrip_and_missing(run_cli):
    _, assets = call(run_cli, "search_assets", {"query": "", "limit": 1})
    asset_id = assets[0]["asset_id"]
    result, asset = call(run_cli, "get_asset_by_id", {"asset_id": asset_id})
    assert result.returncode == 0
    assert asset["asset_id"] == asset_id
    missing, body = call(run_cli, "get_asset_by_id", {"asset_id": "no-such-asset"})
    assert missing.returncode == 1
    assert body["error"] == "asset not found"


def test_list_tools(run_cli):
    for name, args in (
        ("list_fault_codes", {"limit": 5}),
        ("list_data_gaps", {"limit": 5}),
        ("list_recent_exceptions", {"limit": 3}),
    ):
        result, body = call(run_cli, name, args)
        assert result.returncode == 0, (name, result.stderr)
        assert isinstance(body, list)


def test_explain_last_exception(run_cli):
    result, body = call(run_cli, "explain_last_exception")
    assert isinstance(body, dict)
    assert (result.returncode == 1) == ("error" in body)


def test_samsara_status_read_only(run_cli):
    result, body = call(run_cli, "get_samsara_status")
    assert result.returncode == 0
    assert isinstance(body["linked_assets"], int)
    assert body["linked_assets"] >= 0


def test_trigger_sync_gate_and_allowed(run_cli):
    refused, body = call(run_cli, "trigger_sync")
    assert refused.returncode == 1
    assert "requires --allow-writes" in body["error"]
    allowed, run = call(run_cli, "trigger_sync", {}, "--allow-writes")
    assert allowed.returncode == 0, allowed.stderr
    assert run["status"] == "success"
    assert run["asset_count"] > 0
    _, status = call(run_cli, "get_sync_status")
    assert status["latest_run"]["trigger"] == "tools"


def test_unknown_tool_and_bad_args(run_cli):
    unknown, body = call(run_cli, "no_such_tool")
    assert unknown.returncode == 1
    assert "unknown tool" in body["error"]
    bad = run_cli("tools", "call", "get_sync_status", "--args", "not json")
    assert bad.returncode == 1
    assert "invalid --args" in json.loads(bad.stdout)["error"]
    non_object = run_cli("tools", "call", "get_sync_status", "--args", "[]")
    assert non_object.returncode == 1
