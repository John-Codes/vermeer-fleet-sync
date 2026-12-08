"""Shared e2e fixtures: real Atlas test DB and real CLI subprocesses."""

import os
import subprocess
import sys
from pathlib import Path

import pytest
from pymongo import MongoClient

ROOT = Path(__file__).resolve().parents[1]
TEST_DB = "vermeer_sync_test"
REQUIRED = (
    "MONGO_URI",
    "VERMEER_CLIENT_ID",
    "VERMEER_CLIENT_SECRET",
    "VERMEER_USERNAME",
    "VERMEER_PASSWORD",
    "VERMEER_API_KEY",
    "NVIDIA_API_KEY",
)


def dotenv_value(key: str) -> str | None:
    """Read one value from the project .env when running locally."""
    env_path = ROOT / ".env"
    if not env_path.exists():
        return None
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line.startswith(f"{key}="):
            return line.split("=", 1)[1]
    return None


def setting(key: str) -> str | None:
    """Return a setting from the process environment, then .env."""
    return os.environ.get(key) or dotenv_value(key)


@pytest.fixture(scope="session", autouse=True)
def mongo_db():
    """Drop the test collections once, then yield the test database handle."""
    assert TEST_DB.endswith("_test"), "refusing to run against a non-test database"
    uri = setting("MONGO_URI")
    missing = [key for key in REQUIRED if not setting(key)]
    if missing:
        pytest.exit(f"missing e2e settings: {', '.join(missing)}", returncode=2)
    client = MongoClient(uri, serverSelectionTimeoutMS=8000)
    database = client[TEST_DB]
    for name in ("assets", "sync_runs", "exceptions", "fault_codes", "samsara_links"):
        database[name].delete_many({})
    yield database
    client.close()


@pytest.fixture(scope="session")
def cli_env() -> dict[str, str]:
    """Environment for CLI subprocesses, pinned to the test database."""
    env = os.environ.copy()
    env["MONGO_DB"] = TEST_DB
    env["PYTHONPATH"] = str(ROOT / "src") + os.pathsep + env.get("PYTHONPATH", "")
    # Alerts off by default so suite syncs do not email; e2e_alerts opts in.
    env["AGENTMAIL_API_KEY"] = ""
    env["AGENTMAIL_INBOX_ID"] = ""
    assert env["MONGO_DB"].endswith("_test")
    return env


@pytest.fixture(scope="session")
def run_cli(cli_env):
    """Run `python -m vermeer_sync ...` with optional env overrides."""

    def _run(*args: str, env: dict[str, str] | None = None, timeout: int = 240):
        merged = {**cli_env, **(env or {})}
        assert merged["MONGO_DB"].endswith("_test"), "test DB guard tripped"
        return subprocess.run(
            [sys.executable, "-m", "vermeer_sync", *args],
            cwd=ROOT,
            env=merged,
            capture_output=True,
            text=True,
            timeout=timeout,
        )

    return _run
