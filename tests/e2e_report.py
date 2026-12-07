"""E2E: the daily report reflects MongoDB and emails summary-top format."""

import json

import pytest

from conftest import setting
from e2e_alerts import _latest_message, _mail_env, needs_mail


def test_report_json_matches_database(run_cli, mongo_db):
    """`report --json` counts match the real test database."""
    assert run_cli("sync", "--json").returncode == 0
    result = run_cli("report", "--json")
    assert result.returncode == 0, result.stderr
    data = json.loads(result.stdout)
    assert data["assets"] == mongo_db.assets.count_documents({})
    assert data["not_reporting"] == mongo_db.assets.count_documents(
        {"not_reporting": True}
    )
    assert data["runs_24h"] >= 1
    assert data["gap_reason_counts"]


@needs_mail
def test_report_email_summary_then_full_report(run_cli):
    """`report --email` sends the daily summary with the required structure."""
    assert run_cli("sync", "--json").returncode == 0
    result = run_cli("report", "--email", env=_mail_env(), timeout=300)
    assert result.returncode == 0, result.stderr
    assert "sent" in result.stdout
    message = _latest_message()
    assert message["subject"].startswith("vermeer-sync daily")
    text = message["text"]
    assert "CURRENT SUMMARY" in text and "FULL REPORT" in text
    assert text.index("CURRENT SUMMARY") < text.index("FULL REPORT")
    assert "Data gaps by asset" in text
