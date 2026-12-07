"""E2E: email only on errors; clean runs record skipped/no errors."""

import json

import httpx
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


def _latest_message() -> dict:
    """Fetch the newest message in the alert inbox from the real API."""
    inbox = setting("AGENTMAIL_INBOX_ID")
    headers = {"Authorization": f"Bearer {setting('AGENTMAIL_API_KEY')}"}
    listing = httpx.get(
        f"https://api.agentmail.to/v0/inboxes/{inbox}/messages",
        headers=headers, params={"limit": 1}, timeout=30,
    )
    listing.raise_for_status()
    message_id = listing.json()["messages"][0]["message_id"]
    detail = httpx.get(
        f"https://api.agentmail.to/v0/inboxes/{inbox}/messages/{message_id}",
        headers=headers, timeout=30,
    )
    detail.raise_for_status()
    return detail.json()


def test_alert_skipped_when_unconfigured(run_cli, mongo_db):
    """Without AgentMail config the run records alert status skipped."""
    result = run_cli("sync", "--json")
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    run = mongo_db.sync_runs.find_one({"run_id": payload["run_id"]})
    assert run["alert"]["status"] == "skipped"


@needs_mail
def test_clean_run_sends_no_email(run_cli, mongo_db):
    """A configured clean sync stays silent: skipped with reason no errors."""
    result = run_cli("sync", "--json", env=_mail_env(), timeout=300)
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    run = mongo_db.sync_runs.find_one({"run_id": payload["run_id"]})
    assert run["alert"]["status"] == "skipped", run["alert"]
    assert run["alert"]["reason"] == "no errors"


@needs_mail
def test_error_run_sends_summary_then_full_report(run_cli, mongo_db):
    """A failed sync sends one email: CURRENT SUMMARY above FULL REPORT."""
    env = {**_mail_env(), "VERMEER_API_BASE": BAD_BASE}
    result = run_cli("sync", "--json", env=env, timeout=300)
    assert result.returncode == 1
    payload = json.loads(result.stdout)
    run = mongo_db.sync_runs.find_one({"run_id": payload["run_id"]})
    assert run["status"] == "failed"
    assert run["alert"]["status"] == "sent", run["alert"]
    message = _latest_message()
    assert message["subject"].startswith("vermeer-sync ERROR")
    text = message["text"]
    assert "CURRENT SUMMARY" in text and "FULL REPORT" in text
    assert text.index("CURRENT SUMMARY") < text.index("FULL REPORT")
    assert "Exceptions" in text
