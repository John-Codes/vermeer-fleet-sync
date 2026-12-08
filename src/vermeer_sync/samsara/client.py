"""Samsara API client: assets, tags, readings. No delete operation exists."""

import asyncio
from typing import Any, AsyncIterator

import httpx

from vermeer_sync.config import Settings, get_settings
from vermeer_sync.logging_setup import get_logger
from vermeer_sync.vermeer.retry import get_with_retries

log = get_logger(__name__)


class SamsaraClient:
    """Bearer-authenticated calls with retries; writes are paced for limits."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        if not self.settings.samsara_api_key:
            raise ValueError("missing Samsara setting: SAMSARA_API_KEY")
        self._http = httpx.AsyncClient(
            timeout=30,
            headers={"Authorization": f"Bearer {self.settings.samsara_api_key}"},
        )

    async def __aenter__(self) -> "SamsaraClient":
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        await self._http.aclose()

    async def _request(
        self, method: str, path: str, *, params: dict | None = None, json: Any = None
    ) -> httpx.Response:
        url = self.settings.samsara_api_base + path
        response = await get_with_retries(
            lambda: self._http.request(method, url, params=params, json=json),
            label=f"samsara {method} {path}",
            attempts=4,
        )
        try:
            response.raise_for_status()
        except httpx.HTTPStatusError as error:
            raise httpx.HTTPStatusError(
                f"{error} | body: {response.text[:200]}",
                request=error.request, response=error.response,
            ) from error
        return response

    async def iter_assets(self) -> AsyncIterator[dict[str, Any]]:
        """Yield every org asset with externalIds and tags (5 rps limit)."""
        cursor = None
        while True:
            params = {"limit": 100, "includeExternalIds": "true", "includeTags": "true"}
            if cursor:
                params["after"] = cursor
            data = (await self._request("GET", "/assets", params=params)).json()
            for asset in data.get("data", []):
                yield asset
            page = data.get("pagination") or {}
            cursor = page.get("endCursor")
            if not page.get("hasNextPage"):
                return
            await asyncio.sleep(0.25)

    async def get_asset(self, asset_id: str) -> dict[str, Any] | None:
        """Fetch one asset by id via the list filter (no single-GET route)."""
        params = {"ids": asset_id, "includeExternalIds": "true", "includeTags": "true"}
        data = (await self._request("GET", "/assets", params=params)).json()
        items = data.get("data", [])
        return items[0] if items else None

    async def create_asset(self, payload: dict) -> dict[str, Any]:
        await asyncio.sleep(0.7)
        return (await self._request("POST", "/assets", json=payload)).json()["data"]

    async def update_asset(self, asset_id: str, payload: dict) -> dict[str, Any]:
        await asyncio.sleep(0.7)
        response = await self._request(
            "PATCH", "/assets", params={"id": asset_id}, json=payload
        )
        return response.json()["data"]

    async def list_tags(self) -> list[dict[str, Any]]:
        return (await self._request("GET", "/tags", params={"limit": 100})).json().get("data", [])

    async def create_tag(self, name: str) -> dict[str, Any]:
        return (await self._request("POST", "/tags", json={"name": name})).json()["data"]

    async def post_readings(self, datapoints: list[dict]) -> None:
        await self._request("POST", "/readings", json={"data": datapoints})

    async def readings_snapshot(self, entity_id: str, reading_ids: list[str]) -> dict:
        params = {"entityIds": entity_id, "readingIds": ",".join(reading_ids)}
        return (await self._request("GET", "/readings/snapshot", params=params)).json()
