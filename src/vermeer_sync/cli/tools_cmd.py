"""`vermeer-sync tools`: deterministic catalog and single-tool calls for agents."""

import json

import typer

from vermeer_sync.cli.common import echo_json, run
from vermeer_sync.tools.dispatch import dispatch
from vermeer_sync.tools.schemas import TOOLS

tools_app = typer.Typer(help="Deterministic tools for external agents (no LLM).")


def register(app: typer.Typer) -> None:
    app.add_typer(tools_app, name="tools")


@tools_app.command("list")
def list_command() -> None:
    """Print the tool catalog: names, descriptions, JSON argument schemas."""
    echo_json(TOOLS)


@tools_app.command("call")
def call_command(
    name: str = typer.Argument(..., help="Tool name from 'tools list'."),
    args: str = typer.Option("{}", "--args", help="JSON object of tool arguments."),
    allow_writes: bool = typer.Option(
        False, "--allow-writes", help="Permit the trigger_sync write tool."
    ),
) -> None:
    """Run one tool; full JSON to stdout, {"error": ...} + exit 1 on failure."""
    try:
        arguments = json.loads(args)
        if not isinstance(arguments, dict):
            raise ValueError("--args must be a JSON object")
    except (json.JSONDecodeError, ValueError) as error:
        echo_json({"error": f"invalid --args: {error}"})
        raise typer.Exit(code=1) from error
    result = run(dispatch(name, arguments, allow_writes=allow_writes))
    echo_json(result)
    if isinstance(result, dict) and result.get("error"):
        raise typer.Exit(code=1)
