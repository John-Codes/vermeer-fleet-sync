"""Shared Motor client and collection indexes."""

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from pymongo import ASCENDING, DESCENDING

from vermeer_sync.config import get_settings

_client: AsyncIOMotorClient | None = None


def get_client() -> AsyncIOMotorClient:
    """Return the process-wide Motor client, creating it on first use."""
    global _client
    if _client is None:
        settings = get_settings()
        settings.require_mongo()
        _client = AsyncIOMotorClient(
            settings.mongo_uri,
            serverSelectionTimeoutMS=settings.mongo_timeout_ms,
            connectTimeoutMS=settings.mongo_timeout_ms,
            socketTimeoutMS=settings.mongo_timeout_ms * 2,
            appname="vermeer-sync",
        )
    return _client


def get_db() -> AsyncIOMotorDatabase:
    """Return the configured database handle."""
    return get_client()[get_settings().mongo_db]


async def ensure_indexes() -> None:
    """Create the indexes used by assets, sync_runs, exceptions, and fault codes."""
    database = get_db()
    await database.assets.create_index("asset_id", unique=True)
    await database.assets.create_index([("serial_no", ASCENDING)])
    await database.assets.create_index([("name", ASCENDING)])
    await database.assets.create_index([("last_report_at", DESCENDING)])
    await database.sync_runs.create_index([("started_at", DESCENDING)])
    await database.exceptions.create_index([("timestamp", DESCENDING)])
    await database.exceptions.create_index([("run_id", ASCENDING)])
    await database.fault_codes.create_index([("asset_id", ASCENDING)])
    await database.fault_codes.create_index([("last_seen_at", DESCENDING)])


def close_client() -> None:
    """Close and forget the Motor client."""
    global _client
    if _client is not None:
        _client.close()
        _client = None
