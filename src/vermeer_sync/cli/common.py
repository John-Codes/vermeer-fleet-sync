"""Shared helpers for CLI commands."""

import asyncio
import json
from datetime import datetime
from typing import Any, Coroutine


def run(coro: Coroutine[Any, Any, Any]) -> Any:
    """Run one coroutine to completion (one event loop per CLI invocation)."""
    return asyncio.run(coro)


def echo_json(value: Any) -> None:
    """Print a JSON document to stdout."""
    print(json.dumps(value, default=str, indent=2))


def format_dt(value: Any) -> str:
    """Format a datetime for human-readable output, or return a dash."""
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M UTC")
    return str(value) if value else "-"
