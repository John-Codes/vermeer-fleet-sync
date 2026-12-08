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
        "Return the latest sync run, asset/fault counts, and exceptions from the last 24 hours.",
    ),
    _tool(
        "list_recent_exceptions",
        "List recent exception records, newest first.",
        {"limit": {"type": "integer", "minimum": 1, "maximum": 20}},
    ),
    _tool(
        "search_assets",
        "Search assets by name, serial, VIN, make, or model. Returns engine hours, location, and fault summary. Set not_reporting=true for registered assets whose telemetry is not reporting, false for reporting ones.",
        {
            "query": {"type": "string"},
            "not_reporting": {"type": "boolean"},
            "limit": {"type": "integer", "minimum": 1, "maximum": 50},
        },
        required=["query"],
    ),
    _tool(
        "get_asset_by_id",
        "Fetch one asset by VIN or serial-based asset id, including engine hours and location.",
        {"asset_id": {"type": "string"}},
        required=["asset_id"],
    ),
    _tool(
        "list_fault_codes",
        "List stored fault codes. Filter by asset name/model/code text, or by exact asset_id.",
        {
            "query": {"type": "string"},
            "asset_id": {"type": "string"},
            "limit": {"type": "integer", "minimum": 1, "maximum": 100},
        },
    ),
    _tool(
        "list_data_gaps",
        "List assets with null measurement fields and the reason each is null (no_telemetry, stale_report, not_provided_by_api). Use for any question about missing data.",
        {
            "asset_id": {"type": "string"},
            "limit": {"type": "integer", "minimum": 1, "maximum": 200},
        },
    ),
    _tool(
        "get_samsara_status",
        "Samsara bridge status: how many Vermeer assets are linked to branded Samsara assets we created, and the latest bridge run.",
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
