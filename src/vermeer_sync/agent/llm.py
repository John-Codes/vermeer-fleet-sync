"""OpenAI-compatible chat client for the NVIDIA integrate endpoint."""

import httpx

from vermeer_sync.config import Settings, get_settings


class AgentError(RuntimeError):
    """Raised when the model endpoint fails or returns an unusable payload."""


class AgentLLM:
    """Minimal async chat-completions client that supports tool calls."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.settings.require_agent()
        self._http = httpx.AsyncClient(timeout=120.0)

    async def __aenter__(self) -> "AgentLLM":
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        await self._http.aclose()

    async def chat(self, messages: list[dict], tools: list[dict]) -> dict:
        """Send one chat request and return the assistant message dict."""
        payload: dict = {
            "model": self.settings.agent_model,
            "messages": messages,
            "temperature": 0.1,
        }
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"
        response = await self._http.post(
            f"{self.settings.agent_base_url.rstrip('/')}/chat/completions",
            headers={
                "Authorization": f"Bearer {self.settings.nvidia_api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
        )
        if response.status_code >= 400:
            raise AgentError(
                f"model request failed: HTTP {response.status_code} {response.text[:300]}"
            )
        try:
            return response.json()["choices"][0]["message"]
        except (KeyError, IndexError, ValueError) as error:
            raise AgentError("model response did not include a message") from error
