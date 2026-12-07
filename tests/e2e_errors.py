"""E2E: a failed pull records a failed run and an exception document."""

import json

BAD_BASE = "https://webapi.vermeer.com/telematics-does-not-exist"


def test_failed_sync_records_run_and_exception(run_cli, mongo_db):
    """A real 404 from Vermeer produces a failed run and an HTTP exception."""
    assert run_cli("sync", "--json").returncode == 0

    result = run_cli("sync", "--json", env={"VERMEER_API_BASE": BAD_BASE})
    assert result.returncode == 1
    payload = json.loads(result.stdout)
    assert payload["status"] == "failed"
    assert payload["error"]

    run = mongo_db.sync_runs.find_one({"run_id": payload["run_id"]})
    assert run["status"] == "failed"
    assert run["error_summary"]

    exception = mongo_db.exceptions.find_one({"run_id": payload["run_id"]})
    assert exception is not None
    assert exception["stage"] == "vermeer_http"
    assert "404" in exception["message"]
    assert exception["traceback"]
    assert exception["payload_snippet"]


def test_errors_command_lists_recent_exception(run_cli):
    """`errors --json` returns the exception written by the failed sync."""
    result = run_cli("errors", "--json", "--limit", "10")
    assert result.returncode == 0, result.stderr
    exceptions = json.loads(result.stdout)
    assert exceptions
    assert exceptions[0]["stage"] == "vermeer_http"
    assert "404" in exceptions[0]["message"]
    assert exceptions[0]["timestamp"]
