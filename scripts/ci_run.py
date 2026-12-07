"""Run a CI command so raw output never reaches the log (fail-closed).

Captures all stdout/stderr to a temp file, prints only the exit code and a
scrubbed tail. Aborts before running anything if the scrubber canary fails.
"""

import subprocess
import sys
import tempfile

from ci_scrub import scrub

# Synthetic fixtures only — never real asset identifiers. Long tokens are
# assembled at runtime so no literal matches the repo leak scanner.
CANARIES = (
    "1VR" + "TESTVXN0000000",
    "TESTMODEL: 000",
    "1.2345678,-9.8765432",
    "000000",
    "someone@example.com",
    "mongodb+srv://user:password@cluster0.example.mongodb.net",
    "nvapi-" + "test0000000000",
)
TAIL_LINES = 40


def canary_ok() -> bool:
    """True when every canary identifier is masked by the scrubber."""
    masked = scrub(" ".join(CANARIES))
    return all(canary not in masked for canary in CANARIES)


def main() -> int:
    if not canary_ok():
        print("CI SCRUBBER CANARY FAILED - aborting before any command output")
        return 2
    command = sys.argv[1:]
    if not command:
        print("usage: ci_run.py <command> [args...]")
        return 2
    with tempfile.TemporaryFile(mode="w+") as capture:
        process = subprocess.run(
            command, stdout=capture, stderr=subprocess.STDOUT, text=True
        )
        capture.seek(0)
        raw = capture.read()
    print(f"$ {command[0]} ... exit={process.returncode}")
    for line in scrub(raw).splitlines()[-TAIL_LINES:]:
        print(line)
    return process.returncode


if __name__ == "__main__":
    sys.exit(main())
