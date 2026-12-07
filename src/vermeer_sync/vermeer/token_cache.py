"""On-disk bearer token cache shared by CLI invocations."""

import json
import os
import time
from pathlib import Path

CACHE_DIR_MODE = 0o700
CACHE_FILE_MODE = 0o600


def _cache_path() -> Path:
    """Return the token cache path, honoring VERMEER_TOKEN_CACHE."""
    override = os.environ.get("VERMEER_TOKEN_CACHE")
    if override:
        return Path(override).expanduser()
    base = Path(os.environ.get("XDG_CACHE_HOME", "~/.cache")).expanduser()
    return base / "vermeer-sync" / "token.json"


def load_token(client_id: str, username: str) -> str | None:
    """Return a cached token for this client and user when still valid."""
    try:
        data = json.loads(_cache_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if data.get("client_id") != client_id or data.get("username") != username:
        return None
    if float(data.get("expires_at", 0)) - 60 <= time.time():
        return None
    return data.get("token")


def save_token(
    token: str, expires_in: float, client_id: str, username: str
) -> None:
    """Persist a token with 0600 permissions for the next process."""
    path = _cache_path()
    path.parent.mkdir(parents=True, exist_ok=True, mode=CACHE_DIR_MODE)
    payload = {
        "token": token,
        "expires_at": time.time() + expires_in,
        "client_id": client_id,
        "username": username,
    }
    path.write_text(json.dumps(payload), encoding="utf-8")
    os.chmod(path, CACHE_FILE_MODE)


def clear_token() -> None:
    """Delete the cached token when present."""
    try:
        _cache_path().unlink()
    except OSError:
        return
