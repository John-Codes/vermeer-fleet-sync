"""E2E: Fleet API transport failures are retried, logged, and recorded."""

import json

UNREACHABLE_BASE = "https://webapi.vermeer.invalid"


def test_transport_failure_retries_and_records(run_cli, mongo_db):
    """An unreachable API retries with visible logs and records the failure."""
    result = run_cli(
        "sync", "--json", env={"VERMEER_API_BASE": UNREACHABLE_BASE}, timeout=300
    )
    assert result.returncode == 1
    payload = json.loads(result.stdout)
    assert payload["status"] == "failed"
    assert "retry /v1/Fleet" in result.stderr
    exception = mongo_db.exceptions.find_one({"run_id": payload["run_id"]})
    assert exception is not None
    assert exception["stage"] == "vermeer_transport"
    run = mongo_db.sync_runs.find_one({"run_id": payload["run_id"]})
    assert any("retry" in warning for warning in run.get("warnings") or [])


def test_successful_call_needs_no_retries(run_cli):
    """A healthy probe shows no retry warnings."""
    result = run_cli("probe", "--path", "/health")
    assert result.returncode == 0, result.stderr
    assert "retry /health" not in result.stderr
