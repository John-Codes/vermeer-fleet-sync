"""E2E: every sync run records an alert outcome; real sends when configured."""

import json

import pytest

from conftest import setting

BAD_BASE = "https://webapi.vermeer.com/telematics-does-not-exist"

needs_mail = pytest.mark.skipif(
    not setting("AGENTMAIL_API_KEY"), reason="AGENTMAIL_API_KEY not configured"
)


def _mail_env() -> dict[str, str]:
    return {
        "AGENTMAIL_API_KEY": setting("AGENTMAIL_API_KEY") or "",
        "AGENTMAIL_INBOX_ID": setting("AGENTMAIL_INBOX_ID") or "",
    }


def test_alert_skipped_when_unconfigured(run_cli, mongo_db):
    """Without AgentMail config the run records alert status skipped."""
    result = run_cli("sync", "--json")
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    run = mongo_db.sync_runs.find_one({"run_id": payload["run_id"]})
    assert run["alert"]["status"] == "skipped"


@needs_mail
def test_alert_sent_on_success(run_cli, mongo_db):
    """A configured successful sync sends one real summary email."""
    result = run_cli("sync", "--json", env=_mail_env(), timeout=300)
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    run = mongo_db.sync_runs.find_one({"run_id": payload["run_id"]})
    assert run["alert"]["status"] == "sent", run["alert"]
    assert run["alert"]["to"] == "efexzium@gmail.com"


@needs_mail
def test_alert_sent_on_failure(run_cli, mongo_db):
    """A configured failed sync sends one real failure email."""
    env = {**_mail_env(), "VERMEER_API_BASE": BAD_BASE}
    result = run_cli("sync", "--json", env=env, timeout=300)
    assert result.returncode == 1
    payload = json.loads(result.stdout)
    run = mongo_db.sync_runs.find_one({"run_id": payload["run_id"]})
    assert run["status"] == "failed"
    assert run["alert"]["status"] == "sent", run["alert"]
