"""E2E: raw GPS coordinates become normalized locations; reporting flags exist."""

import json


def test_raw_gps_is_normalized(run_cli, mongo_db):
    """An asset with raw coordinates gets a matching normalized location."""
    assert run_cli("sync", "--json").returncode == 0
    query = {"raw.equipmentMeasurements.location.Latitude": {"$ne": None}}
    document = mongo_db.assets.find_one(query)
    assert document is not None
    raw = document["raw"]["equipmentMeasurements"]["location"]
    location = document["location"]
    assert location is not None
    assert abs(location["latitude"] - raw["Latitude"]) < 1e-6
    assert abs(location["longitude"] - raw["Longitude"]) < 1e-6
    assert location["source"] in ("location", "productivityDrills")


def test_location_visible_via_assets_command(run_cli, mongo_db):
    """`assets --json` exposes the normalized location."""
    assert run_cli("sync", "--json").returncode == 0
    document = mongo_db.assets.find_one({"location": {"$ne": None}})
    assert document is not None
    query = document["serial_no"] or document["vin"]
    result = run_cli("assets", query, "--json")
    assert result.returncode == 0, result.stderr
    rows = json.loads(result.stdout)
    match = next(row for row in rows if row["asset_id"] == document["asset_id"])
    assert match["location"]["latitude"] == document["location"]["latitude"]


def test_reporting_flags_present(run_cli, mongo_db):
    """Every asset carries reporting flags; registered non-reporters exist."""
    assert run_cli("sync", "--json").returncode == 0
    assert mongo_db.assets.count_documents({}) >= 1
    for document in mongo_db.assets.find({}, {"has_telemetry": 1, "not_reporting": 1}):
        assert isinstance(document["has_telemetry"], bool)
        assert isinstance(document["not_reporting"], bool)
    assert mongo_db.assets.count_documents({"not_reporting": True}) >= 1


def test_assets_reporting_filter(run_cli, mongo_db):
    """`assets --not-reporting/--reporting` splits the fleet by reporting state."""
    assert run_cli("sync", "--json").returncode == 0
    silent = run_cli("assets", "--not-reporting", "--json", "--limit", "200")
    assert silent.returncode == 0, silent.stderr
    rows = json.loads(silent.stdout)
    assert rows and all(row["not_reporting"] is True for row in rows)
    assert len(rows) == mongo_db.assets.count_documents({"not_reporting": True})
    reporting = run_cli("assets", "--reporting", "--json", "--limit", "200")
    assert reporting.returncode == 0, reporting.stderr
    rows = json.loads(reporting.stdout)
    assert rows and all(row["not_reporting"] is False for row in rows)
