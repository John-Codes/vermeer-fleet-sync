"""E2E: status reflects the real test database."""

import json
from datetime import datetime, timedelta, timezone


def test_status_matches_database(run_cli, mongo_db):
    """Status counts and latest-run state match what MongoDB holds."""
    assert run_cli("sync", "--json").returncode == 0
    result = run_cli("status", "--json")
    assert result.returncode == 0, result.stderr
    status = json.loads(result.stdout)
    assert status["database"].endswith("_test")
    assert status["asset_count"] == mongo_db.assets.count_documents({})
    expected_silent = mongo_db.assets.count_documents({"not_reporting": True})
    assert status["not_reporting_asset_count"] == expected_silent
    assert status["run_count"] == mongo_db.sync_runs.count_documents({})
    assert status["latest_run"]["status"] == "success"
    since = datetime.now(timezone.utc) - timedelta(hours=24)
    expected = mongo_db.exceptions.count_documents({"timestamp": {"$gte": since}})
    assert status["exception_count_24h"] == expected
