"""Thin Vermeer Fleet API client with token retry and pagination."""

from typing import Any, AsyncIterator

import httpx

from vermeer_sync.config import Settings, get_settings
from vermeer_sync.vermeer.auth import VermeerAuth
from vermeer_sync.vermeer.http_utils import (
    AEMP_JSON,
    EXTENDED_JSON,
    api_url,
    auth_headers,
    is_token_rejection,
)
from vermeer_sync.vermeer.models import FleetPage
from vermeer_sync.vermeer.retry import get_with_retries


class VermeerClient:
    """Call the Vermeer Fleet API with the `KeyId` header and a bearer token."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.settings.require_vermeer()
        self._http = httpx.AsyncClient(timeout=self.settings.vermeer_timeout_seconds)
        self._auth = VermeerAuth(self.settings, self._http)
        self.last_payload_snippet: str | None = None

    async def __aenter__(self) -> "VermeerClient":
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        await self._http.aclose()

    def _url(self, path: str) -> str:
        """Join the configured base URL with an API path."""
        return api_url(self.settings, path)

    async def _get(
        self,
        path: str,
        params: dict[str, Any] | None = None,
        accept: str = EXTENDED_JSON,
    ) -> httpx.Response:
        """GET a path, refreshing the token once on a token-expiry 401."""
        for attempt in (0, 1):
            token = await self._auth.token(force=attempt == 1)
            response = await get_with_retries(
                lambda: self._http.get(
                    self._url(path),
                    params=params,
                    headers=auth_headers(self.settings, token, accept),
                ),
                label=path,
                attempts=self.settings.vermeer_retry_attempts,
            )
            self.last_payload_snippet = response.text[:2000]
            if (
                response.status_code == 401
                and attempt == 0
                and is_token_rejection(response)
            ):
                continue
            response.raise_for_status()
            return response
        raise RuntimeError("unreachable")

    async def get_fleet_page(self, page: int, telemetry_only: bool) -> FleetPage:
        """Fetch one fleet page in the extended JSON shape."""
        response = await self._get(
            "/v1/Fleet",
            {"telemetryOnly": str(telemetry_only).lower(), "page": page},
        )
        return FleetPage.model_validate(response.json())

    async def iter_assets(
        self, telemetry_only: bool = False, max_pages: int = 100
    ) -> AsyncIterator[dict[str, Any]]:
        """Yield every asset, following pages until the fleet is exhausted."""
        page = 1
        while page <= max_pages:
            fleet = await self.get_fleet_page(page, telemetry_only)
            items = fleet.items
            for item in items:
                yield item
            if not items or fleet.last_page_exceeded:
                return
            if fleet.total_count and page * max(fleet.limit, 1) >= fleet.total_count:
                return
            page += 1

    async def get_equipment(self, vin: str) -> dict[str, Any]:
        """Fetch a single equipment summary by VIN."""
        response = await self._get(f"/v1/Fleet/Equipment/{vin}")
        return response.json()

    async def get_faults(
        self, vin: str, start: str, end: str
    ) -> list[dict[str, Any]]:
        """Fetch fault-code events for one VIN in a time window."""
        path = f"/v1/Fleet/Equipment/{vin}/Faults/{start}/{end}"
        response = await self._get(path, accept=AEMP_JSON)
        payload = response.json()
        return list(payload.get("FaultCode") or [])

    async def health(self) -> dict[str, Any]:
        """Return the API health payload."""
        response = await self._get("/health", accept=AEMP_JSON)
        return response.json()
