"""The agent tool-calling loop."""

import json
from collections.abc import Callable
from typing import Any

from vermeer_sync.agent.llm import AgentLLM
from vermeer_sync.agent.tool_schemas import TOOLS
from vermeer_sync.agent.tools import dispatch

SYSTEM_PROMPT = """You are the vermeer-sync operator assistant.
Use tools to answer questions about Vermeer assets, sync runs, and failures.
Never invent data; base every answer on tool results.
For engine hours/location/fault-code questions, use search_assets/get_asset_by_id and list_fault_codes.
For reporting questions, use search_assets with not_reporting=true (registered but telemetry silent) or false; never guess reporting state from a plain text search.
For missing/null data questions, use list_data_gaps and report the reason (no_telemetry, stale_report, not_provided_by_api); never hide nulls.
If a tool returns an error, explain it and suggest the next step.
trigger_sync only works when the operator enables writes.
Be concise and mention which tool result supports your answer."""


async def run_agent(
    question: str,
    *,
    allow_writes: bool = False,
    on_tool: Callable[[str, dict[str, Any]], None] | None = None,
) -> str:
    """Answer one question with a bounded tool-calling loop."""
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": question},
    ]
    async with AgentLLM() as llm:
        for _ in range(llm.settings.agent_max_tool_rounds):
            message = await llm.chat(messages, TOOLS)
            tool_calls = message.get("tool_calls") or []
            if not tool_calls:
                content = (message.get("content") or "").strip()
                return content or "(the model returned no answer)"
            messages.append(
                {
                    "role": "assistant",
                    "content": message.get("content"),
                    "tool_calls": tool_calls,
                }
            )
            for call in tool_calls:
                function = call.get("function") or {}
                name = function.get("name", "")
                try:
                    arguments = json.loads(function.get("arguments") or "{}")
                except json.JSONDecodeError:
                    arguments = {}
                if on_tool:
                    on_tool(name, arguments)
                result = await dispatch(name, arguments, allow_writes=allow_writes)
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call.get("id"),
                        "content": result,
                    }
                )
    return "Stopped after the maximum number of tool rounds."
