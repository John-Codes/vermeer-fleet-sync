"""Shared HTTP constants and header helpers for Vermeer API calls."""

import httpx

from vermeer_sync.config import Settings

EXTENDED_JSON = "application/x.extended+json"
AEMP_JSON = "application/x.iso15143-3.v20161201+json"


def auth_headers(settings: Settings, token: str, accept: str) -> dict[str, str]:
    """Build authenticated request headers for the Fleet API."""
    return {
        "Authorization": f"Bearer {token}",
        "KeyId": settings.vermeer_api_key,
        "Accept": accept,
    }


def api_url(settings: Settings, path: str) -> str:
    """Join the configured API base URL with a path."""
    return f"{settings.vermeer_api_base.rstrip('/')}/{path.lstrip('/')}"


def is_token_rejection(response: httpx.Response) -> bool:
    """Return True when a 401 looks like an expired or invalid bearer token."""
    if "www-authenticate" in response.headers:
        return True
    body = response.text.lower()
    return "token" in body or "expired" in body
