"""AgentMail send channel (https://agentmail.to). Needs AGENTMAIL_API_KEY."""

import httpx

from vermeer_sync.config import get_settings


async def send_email(subject: str, text: str, to: str) -> dict:
    """Send one plain-text email; raise on missing config or API rejection."""
    settings = get_settings()
    if not settings.agentmail_api_key or not settings.agentmail_inbox_id:
        raise RuntimeError(
            "AgentMail is not configured: set AGENTMAIL_API_KEY and AGENTMAIL_INBOX_ID."
        )
    url = (
        f"{settings.agentmail_base_url}/inboxes/"
        f"{settings.agentmail_inbox_id}/messages/send"
    )
    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.post(
            url,
            json={"to": [to], "subject": subject, "text": text},
            headers={"Authorization": f"Bearer {settings.agentmail_api_key}"},
        )
    if response.status_code not in (200, 201, 202):
        raise RuntimeError(
            f"AgentMail rejected the send ({response.status_code}): {response.text[:300]}"
        )
    return {"ok": True, "to": to}
