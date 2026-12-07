"""Vermeer OAuth: password grant with disk cache and bounded retries."""

import asyncio
import time

import httpx

from vermeer_sync.config import Settings
from vermeer_sync.logging_setup import get_logger
from vermeer_sync.vermeer.retry import backoff_delay
from vermeer_sync.vermeer.token_cache import load_token, save_token

TOKEN_ATTEMPTS = 10
RETRYABLE_STATUS = {400, 401, 429, 500, 502, 503, 504}

log = get_logger(__name__)


class VermeerAuthError(RuntimeError):
    """Raised when the Vermeer token endpoint rejects a request."""

    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class VermeerAuth:
    """Cache (memory + disk) and refresh the bearer token for Fleet calls."""

    def __init__(self, settings: Settings, http: httpx.AsyncClient) -> None:
        self._settings = settings
        self._http = http
        self._token: str | None = None
        self._expires_at = 0.0
        self._lock = asyncio.Lock()

    async def token(self, force: bool = False) -> str:
        """Return a valid token, reusing the disk cache when possible."""
        async with self._lock:
            if not force:
                if self._token and time.monotonic() < self._expires_at - 60:
                    return self._token
                cached = load_token(
                    self._settings.vermeer_client_id, self._settings.vermeer_username
                )
                if cached:
                    self._token = cached
                    self._expires_at = time.monotonic() + 300
                    return cached
            await self._refresh()
            return self._token  # type: ignore[return-value]

    async def _request_token(self) -> dict:
        """POST the resource-owner password grant once."""
        settings = self._settings
        response = await self._http.post(
            settings.vermeer_token_url,
            auth=httpx.BasicAuth(
                settings.vermeer_client_id, settings.vermeer_client_secret
            ),
            data={
                "grant_type": "password",
                "username": settings.vermeer_username,
                "password": settings.vermeer_password,
                "scope": settings.vermeer_scope,
            },
            headers={"Accept": "application/json"},
        )
        if response.status_code >= 400:
            raise VermeerAuthError(
                f"token request failed: HTTP {response.status_code} {response.text[:300]}",
                status_code=response.status_code,
            )
        return response.json()

    async def _refresh(self) -> None:
        """Request a token, retrying the flaky SSO endpoint with backoff."""
        last_error: Exception | None = None
        for attempt in range(TOKEN_ATTEMPTS):
            try:
                payload = await self._request_token()
            except VermeerAuthError as error:
                last_error = error
                if error.status_code not in RETRYABLE_STATUS:
                    raise
            except httpx.TransportError as error:
                last_error = error
            else:
                token = payload.get("access_token")
                if not token:
                    raise VermeerAuthError("token response did not include access_token")
                expires_in = float(payload.get("expires_in", 1800))
                self._token = token
                self._expires_at = time.monotonic() + expires_in
                save_token(
                    token,
                    expires_in,
                    self._settings.vermeer_client_id,
                    self._settings.vermeer_username,
                )
                return
            if attempt < TOKEN_ATTEMPTS - 1:
                delay = backoff_delay(attempt)
                log.warning(
                    "retry sso attempt=%d reason=%s delay=%.2fs",
                    attempt + 1, type(last_error).__name__, delay,
                )
                await asyncio.sleep(delay)
        raise last_error or VermeerAuthError("token request failed")
