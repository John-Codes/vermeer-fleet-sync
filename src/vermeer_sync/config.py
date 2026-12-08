"""Environment-backed settings for vermeer-sync."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

_PROJECT_ENV = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    """All runtime configuration, loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=(str(_PROJECT_ENV), ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    vermeer_client_id: str = ""
    vermeer_client_secret: str = ""
    vermeer_username: str = ""
    vermeer_password: str = ""
    vermeer_api_key: str = ""
    vermeer_token_url: str = "https://sso.vermeer.com/nidp/oauth/nam/token"
    vermeer_api_base: str = "https://webapi.vermeer.com/telematics"
    vermeer_scope: str = "openid profile"
    vermeer_timeout_seconds: float = 30.0
    vermeer_retry_attempts: int = 4

    samsara_api_key: str = ""
    samsara_api_base: str = "https://api.samsara.com"

    agentmail_api_key: str = ""
    agentmail_inbox_id: str = ""
    agentmail_base_url: str = "https://api.agentmail.to/v0"
    alert_email_to: str = "efexzium@gmail.com"

    mongo_uri: str = ""
    mongo_db: str = "vermeer_sync"
    mongo_timeout_ms: int = 8000

    nvidia_api_key: str = ""
    agent_base_url: str = "https://integrate.api.nvidia.com/v1"
    agent_model: str = "nvidia/nemotron-3.5-lightning-30b-a3b"
    agent_max_tool_rounds: int = 6

    log_level: str = "INFO"

    store_raw_payload: bool = True
    store_owner_pii: bool = False

    def require_vermeer(self) -> None:
        """Raise ValueError when any Vermeer credential is missing."""
        missing = [
            name
            for name, value in {
                "VERMEER_CLIENT_ID": self.vermeer_client_id,
                "VERMEER_CLIENT_SECRET": self.vermeer_client_secret,
                "VERMEER_USERNAME": self.vermeer_username,
                "VERMEER_PASSWORD": self.vermeer_password,
                "VERMEER_API_KEY": self.vermeer_api_key,
            }.items()
            if not value
        ]
        if missing:
            raise ValueError(f"missing Vermeer settings: {', '.join(missing)}")

    def require_mongo(self) -> None:
        """Raise ValueError when the MongoDB URI is missing."""
        if not self.mongo_uri:
            raise ValueError("missing MongoDB setting: MONGO_URI")

    def require_agent(self) -> None:
        """Raise ValueError when the NVIDIA API key is missing."""
        if not self.nvidia_api_key:
            raise ValueError("missing agent setting: NVIDIA_API_KEY")

    @property
    def is_test_database(self) -> bool:
        """Return True when the configured database name ends in `_test`."""
        return self.mongo_db.endswith("_test")


@lru_cache
def get_settings() -> Settings:
    """Return the cached settings instance."""
    return Settings()
