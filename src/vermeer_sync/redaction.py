"""Redaction helpers so secrets and tokens never reach logs or MongoDB."""

import json
import re
from typing import Any

_PATTERNS = (
    (re.compile(r"(?i)(authorization:\s*bearer\s+)\S+"), r"\1<redacted>"),
    (re.compile(r"(?i)(keyid:\s*)\S+"), r"\1<redacted>"),
    (re.compile(r"(?i)(password=)[^&\s]+"), r"\1<redacted>"),
    (re.compile(r"(?i)(client_secret=)[^&\s]+"), r"\1<redacted>"),
    (re.compile(r"(?i)(access_token[\"']?\s*[:=]\s*[\"']?)[^\s\"',]+"), r"\1<redacted>"),
    (re.compile(r"(mongodb(?:\+srv)?://[^:/\s]+:)[^@\s]+@"), r"\1<redacted>@"),
    (re.compile(r"(nvapi-)[A-Za-z0-9_-]+"), r"\1<redacted>"),
    (re.compile(r"(samsara_api_)[A-Za-z0-9]+"), r"\1<redacted>"),
)


def redact_text(text: str) -> str:
    """Return text with tokens, passwords, keys, and Mongo credentials masked."""
    for pattern, replacement in _PATTERNS:
        text = pattern.sub(replacement, text)
    from vermeer_sync.config import get_settings

    agentmail_key = get_settings().agentmail_api_key
    if agentmail_key:
        text = text.replace(agentmail_key, "<redacted>")
    return text


def redact_value(value: Any) -> Any:
    """Recursively redact every string inside a dict, list, or scalar."""
    if isinstance(value, str):
        return redact_text(value)
    if isinstance(value, dict):
        return {key: redact_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [redact_value(item) for item in value]
    return value


def redact_payload(value: Any, limit: int = 2000) -> str:
    """Serialize a payload to redacted JSON and truncate it to `limit` chars."""
    try:
        text = json.dumps(redact_value(value), default=str)
    except (TypeError, ValueError):
        text = str(value)
    return text[:limit]
