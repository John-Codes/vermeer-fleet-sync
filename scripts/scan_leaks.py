"""Fail when tracked files contain asset identifiers or credentials."""

import re
import subprocess
import sys

PATTERNS = (
    ("VIN", re.compile(r"\b[A-HJ-NPR-Z0-9]{17}\b")),
    ("mongo-uri", re.compile(r"mongodb(?:\+srv)?://(?!user:password@cluster0\.example)\S+")),
    ("nvidia-key", re.compile(r"\bnvapi-[A-Za-z0-9_-]{8,}")),
    ("samsara-key", re.compile(r"\bsamsara_api_[A-Za-z0-9]{8,}")),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{20,}")),
    ("api-key", re.compile(r"\b(?:am|sk)-[A-Za-z0-9_-]{16,}")),
    ("gps", re.compile(r"-?\d{2}\.\d{5,}")),
)


def main() -> int:
    files = subprocess.run(
        ["git", "ls-files"], capture_output=True, text=True, check=True
    ).stdout.split()
    hits = []
    for name in files:
        try:
            text = open(name, encoding="utf-8", errors="ignore").read()
        except OSError:
            continue
        for label, pattern in PATTERNS:
            for match in pattern.finditer(text):
                hits.append(f"{name}: {label}: {match.group()[:12]}...")
    if hits:
        print("LEAK SCAN FAILED:")
        print("\n".join(hits[:20]))
        return 1
    print(f"leak scan clean ({len(files)} files)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
