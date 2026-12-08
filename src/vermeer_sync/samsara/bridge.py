"""Push plan and branding: create missing assets, update only our own links."""

from typing import Any

from vermeer_sync.db import assets as assets_repo
from vermeer_sync.db import samsara_links as links_repo
from vermeer_sync.samsara.client import SamsaraClient

BRAND_PREFIX = "2027 Vermeer Live "
BRAND_TAG = "Vermeer 2027 Live"


def brand_name(asset: dict[str, Any]) -> str:
    """Samsara create accepts letters/numbers/spaces only — no punctuation."""
    name = (asset.get("name") or asset.get("asset_id") or "asset")
    name = "".join(ch if ch.isalnum() or ch == " " else " " for ch in name)
    return (BRAND_PREFIX + " ".join(name.split()))[:120]


def create_payload(asset: dict[str, Any], tag_id: str, notes: str) -> dict[str, Any]:
    """Branded create payload; real model year, never a falsified one."""
    vin = asset.get("vin")
    payload: dict[str, Any] = {
        "name": brand_name(asset),
        "type": "equipment",
        "make": "Vermeer",
        "notes": notes,
        "tagIds": [tag_id],
        "externalIds": {"vermeerAssetId": asset["asset_id"]},
        "readingsIngestionEnabled": True,
    }
    if vin:
        payload["vin"] = vin
        payload["serialNumber"] = vin
        payload["externalIds"]["vermeerVin"] = vin
    elif asset.get("serial_no"):
        payload["serialNumber"] = asset["serial_no"]
    if asset.get("model"):
        payload["model"] = asset["model"]
    try:
        if asset.get("year"):
            payload["year"] = int(asset["year"])
    except (TypeError, ValueError):
        pass
    return payload


def _existing_ids(inventory: list[dict]) -> set[str]:
    ids: set[str] = set()
    for asset in inventory:
        for key in ("serialNumber", "vin"):
            if asset.get(key):
                ids.add(asset[key].upper())
        for value in (asset.get("externalIds") or {}).values():
            ids.add(str(value).upper())
    return ids


async def build_plan(client: SamsaraClient) -> dict[str, Any]:
    """Creates for unlinked Vermeer assets; updates ONLY for our links.

    Pre-existing Samsara matches are reported as deprecated-existing and
    are never write targets.
    """
    vermeer = await assets_repo.search_assets(None, 200)
    links = {link["vermeer_asset_id"]: link for link in await links_repo.all_links()}
    inventory = [asset async for asset in client.iter_assets()]
    existing = _existing_ids(inventory)
    creates, updates, deprecated = [], [], []
    for asset in vermeer:
        link = links.get(asset["asset_id"])
        if link:
            updates.append({"vermeer": asset, "link": link})
            continue
        creates.append(asset)
        keys = [k.upper() for k in (asset.get("vin"), asset.get("serial_no")) if k]
        if any(key in existing for key in keys):
            deprecated.append(asset["asset_id"])
    return {
        "creates": creates,
        "updates": updates,
        "deprecated_existing": deprecated,
        "inventory_count": len(inventory),
    }
