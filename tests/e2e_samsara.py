"""E2E: Samsara bridge plan, write gate, and safety invariant.

Live-API tests are permission-gated (SAMSARA_LIVE_OK=1 + key) per user rule
2026-12-08: never touch Samsara without explicit permission. Offline tests
below prove the write gate, readings math, and notes limit with no API contact.
"""

import json
import os

import pytest

from conftest import setting

needs_samsara = pytest.mark.skipif(
    not (setting("SAMSARA_API_KEY") and os.environ.get("SAMSARA_LIVE_OK") == "1"),
    reason="live Samsara tests require explicit user permission (SAMSARA_LIVE_OK=1)",
)


@needs_samsara
def test_preview_plans_creates_only(run_cli, mongo_db):
    """With no links, every Vermeer asset is a create; nothing is an update."""
    assert run_cli("sync", "--json").returncode == 0
    result = run_cli("samsara", "preview", "--json", timeout=300)
    assert result.returncode == 0, result.stderr
    plan = json.loads(result.stdout)
    assert len(plan["creates"]) == mongo_db.assets.count_documents({})
    assert plan["updates"] == []
    assert plan["inventory_count"] >= 1
    assert all(name.startswith("2027 Vermeer Live ") for name in plan["creates"])


def test_push_requires_allow_writes(run_cli):
    """Push without the write flag refuses before any API call."""
    result = run_cli("samsara", "push")
    assert result.returncode == 1
    assert "--allow-writes" in result.stdout


@needs_samsara
def test_update_refused_without_ownership_marker(run_cli, mongo_db):
    """A link to a non-owned/nonexistent Samsara id is refused, never patched."""
    assert run_cli("sync", "--json").returncode == 0
    asset = mongo_db.assets.find_one({"has_telemetry": True})
    mongo_db.samsara_links.insert_one({
        "vermeer_asset_id": asset["asset_id"],
        "samsara_asset_id": "999999999999999",
        "created_by_us": True,
        "last_readings": {},
    })
    result = run_cli(
        "samsara", "push", "--allow-writes", "--asset-id", asset["asset_id"],
        "--json", timeout=300,
    )
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["updated"] == 0
    assert payload["skipped"] == 1
    exception = mongo_db.exceptions.find_one({"stage": "samsara_safety"})
    assert exception is not None


def test_readings_payloads_from_real_data(run_cli, mongo_db):
    """Datapoints convert hours to seconds, carry GPS, and respect monotonicity."""
    assert run_cli("sync", "--json").returncode == 0
    asset = mongo_db.assets.find_one(
        {"engine_hours": {"$ne": None}, "location": {"$ne": None}}
    )
    assert asset is not None
    from vermeer_sync.samsara.readings import build_readings

    points = build_readings(asset, "123", {})
    by_series = {p["readingId"]: p for p in points}
    assert abs(by_series["engineHours"]["value"] - asset["engine_hours"] * 3600) < 1
    gps = by_series["gps"]["value"]
    assert gps["latitude"] == asset["location"]["latitude"]
    assert gps["speed"] == 0.0
    assert all(p["happenedAtTime"].endswith("Z") for p in points)
    last = {p["readingId"]: p["happenedAtTime"] for p in points}
    assert build_readings(asset, "123", last) == []


def test_notes_fit_samsara_limit(run_cli, mongo_db):
    """Notes stay within Samsara's 255-character limit, faults included."""
    assert run_cli("sync", "--json").returncode == 0
    from vermeer_sync.samsara.notes import build_notes

    for asset in mongo_db.assets.find({}).limit(48):
        notes = build_notes(asset, [])
        assert len(notes) <= 255
        assert "Vermeer live bridge" in notes


def test_status_reports_links(run_cli, mongo_db):
    result = run_cli("samsara", "status", "--json")
    assert result.returncode == 0, result.stderr
    data = json.loads(result.stdout)
    assert data["linked_assets"] == mongo_db.samsara_links.count_documents(
        {"created_by_us": True}
    )
