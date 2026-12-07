"""E2E: CI leak defenses mask identifiers and fail closed."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FAKE_VIN = "1VR" + "TESTVXN0000000"
SAMPLE = (
    f"asset TESTMODEL: 000 vin {FAKE_VIN} at 1.2345678,-9.8765432 "
    "serial 000000 uri mongodb+srv://user:password@cluster0.example.mongodb.net "
    "mail a@b.com"
)


def _script(name: str, *args: str, stdin: str | None = None):
    return subprocess.run(
        [sys.executable, str(ROOT / "scripts" / name), *args],
        input=stdin, capture_output=True, text=True, timeout=60, cwd=ROOT,
    )


def test_scrubber_masks_identifiers():
    """Every identifier class is masked in scrubber output."""
    result = _script("ci_scrub.py", stdin=SAMPLE)
    assert result.returncode == 0
    for secret in ("TESTMODEL: 000", FAKE_VIN, "1.2345678", "000000",
                   "mongodb+srv", "a@b.com"):
        assert secret not in result.stdout
    assert "<VIN>" in result.stdout and "<gps>" in result.stdout


def test_wrapper_never_prints_raw_output():
    """ci_run masks identifiers even when the command prints them."""
    result = _script("ci_run.py", "echo", SAMPLE)
    assert result.returncode == 0
    assert FAKE_VIN not in result.stdout
    assert "<VIN>" in result.stdout


def test_leak_scan_passes_on_repo():
    """The tracked repository contains no identifiers or credentials."""
    result = _script("scan_leaks.py")
    assert result.returncode == 0, result.stdout
