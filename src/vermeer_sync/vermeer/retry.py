"""Bounded HTTP retries with jittered backoff; every retry is logged."""

import asyncio
import random
from typing import Awaitable, Callable

import httpx

from vermeer_sync.logging_setup import get_logger

RETRYABLE_STATUS = {429, 500, 502, 503, 504}
MAX_DELAY = 8.0
MAX_RETRY_AFTER = 30.0

log = get_logger(__name__)


def backoff_delay(attempt: int, retry_after: str | None = None) -> float:
    """Jittered exponential delay; honor a numeric Retry-After when present."""
    if retry_after:
        try:
            return min(float(retry_after), MAX_RETRY_AFTER)
        except ValueError:
            pass
    return min(0.5 * (2**attempt), MAX_DELAY) + random.uniform(0, 0.3)


async def get_with_retries(
    send: Callable[[], Awaitable[httpx.Response]], *, label: str, attempts: int
) -> httpx.Response:
    """GET with retries on retryable statuses and transport errors.

    Returns the final response even when still retryable so the caller can
    raise with its own context; raises only when the last attempt was a
    transport error.
    """
    response: httpx.Response | None = None
    last_error: httpx.TransportError | None = None
    for attempt in range(max(attempts, 1)):
        try:
            response = await send()
        except httpx.TransportError as error:
            last_error = error
            response = None
            reason = type(error).__name__
        else:
            if response.status_code not in RETRYABLE_STATUS:
                return response
            reason = f"HTTP {response.status_code}"
        if attempt < attempts - 1:
            retry_after = (
                response.headers.get("Retry-After") if response is not None else None
            )
            delay = backoff_delay(attempt, retry_after)
            log.warning(
                "retry %s attempt=%d reason=%s delay=%.2fs",
                label, attempt + 1, reason, delay,
            )
            await asyncio.sleep(delay)
    if response is not None:
        return response
    raise last_error  # type: ignore[misc]
