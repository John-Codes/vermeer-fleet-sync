"""Read-only API inspection helpers used by `vermeer-sync probe`."""

import httpx

from vermeer_sync.config import get_settings
from vermeer_sync.vermeer.auth import VermeerAuth
from vermeer_sync.vermeer.http_utils import (
    EXTENDED_JSON,
    api_url,
    auth_headers,
)


async def _client() -> tuple[httpx.AsyncClient, str]:
    """Open an HTTP client and acquire a bearer token."""
    settings = get_settings()
    settings.require_vermeer()
    http = httpx.AsyncClient(timeout=settings.vermeer_timeout_seconds)
    token = await VermeerAuth(settings, http).token()
    return http, token


async def probe(
    path: str, accept: str | None = None
) -> tuple[int, dict[str, str], str]:
    """Call any API path and return status, headers, and body without raising."""
    settings = get_settings()
    http, token = await _client()
    try:
        response = await http.get(
            api_url(settings, path),
            headers=auth_headers(settings, token, accept or EXTENDED_JSON),
        )
        return response.status_code, dict(response.headers), response.text
    finally:
        await http.aclose()


async def token_preview() -> str:
    """Return a non-sensitive token preview (length and first 6 chars)."""
    http, token = await _client()
    await http.aclose()
    return f"{token[:6]}... ({len(token)} chars)"
