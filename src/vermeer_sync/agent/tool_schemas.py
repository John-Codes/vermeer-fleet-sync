"""JSON tool definitions exposed to the model."""


def _tool(
    name: str,
    description: str,
    properties: dict | None = None,
    required: list[str] | None = None,
) -> dict:
    """Build one OpenAI-style function tool definition."""
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": properties or {},
                "required": required or [],
            },
        },
    }


TOOLS = [
    _tool(
        "get_sync_status",
        "Return the latest sync run, asset counts, and exceptions from the last 24 hours.",
    ),
    _tool(
        "list_recent_exceptions",
        "List recent exception records, newest first.",
        {"limit": {"type": "integer", "minimum": 1, "maximum": 20}},
    ),
    _tool(
        "search_assets",
        "Search assets by name, serial number, VIN, make, or model.",
        {
            "query": {"type": "string"},
            "limit": {"type": "integer", "minimum": 1, "maximum": 50},
        },
        required=["query"],
    ),
    _tool(
        "get_asset_by_id",
        "Fetch one asset by VIN or serial-based asset id.",
        {"asset_id": {"type": "string"}},
        required=["asset_id"],
    ),
    _tool(
        "trigger_sync",
        "Run a fresh Vermeer sync into MongoDB. Requires operator write permission.",
    ),
    _tool(
        "explain_last_exception",
        "Return the most recent exception with traceback and context so you can explain it.",
    ),
]
