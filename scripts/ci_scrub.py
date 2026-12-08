"""Mask asset identifiers and secrets in CI output (stdin -> stdout)."""

import re
import sys

PATTERNS = (
    (re.compile(r"\b[A-HJ-NPR-Z0-9]{17}\b"), "<VIN>"),
    (re.compile(r"\b[A-Z][A-Z0-9]{2,}:\s*\d+\b"), "<asset-name>"),
    (re.compile(r"-?\d{1,3}\.\d{4,}"), "<gps>"),
    (re.compile(r"(?<![\d.])\d{6}(?![\d.])"), "<serial>"),
    (re.compile(r"mongodb(?:\+srv)?://\S+"), "<mongo-uri>"),
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "<email>"),
    (re.compile(r"(?i)bearer\s+\S+"), "Bearer <redacted>"),
    (re.compile(r"\beyJ[A-Za-z0-9_-]{10,}"), "<token>"),
    (re.compile(r"\bnvapi-[A-Za-z0-9_-]+"), "<redacted>"),
    (re.compile(r"\bsamsara_api_[A-Za-z0-9]+"), "<redacted>"),
    (re.compile(r"\b(?:am|sk)-[A-Za-z0-9_-]{10,}"), "<redacted>"),
    (re.compile(r"\b[a-f0-9]{32,}\b"), "<hex-id>"),
)


def scrub(text: str) -> str:
    """Return text with asset identifiers and credentials masked."""
    for pattern, replacement in PATTERNS:
        text = pattern.sub(replacement, text)
    return text


if __name__ == "__main__":
    for line in sys.stdin:
        sys.stdout.write(scrub(line))
