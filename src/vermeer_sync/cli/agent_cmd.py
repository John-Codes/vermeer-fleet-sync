"""`vermeer-sync agent` one-shot and interactive commands."""

import asyncio
import json

import typer

from vermeer_sync.agent.llm import AgentError
from vermeer_sync.agent.loop import run_agent
from vermeer_sync.config import get_settings


def _trace_tool(name: str, arguments: dict) -> None:
    """Print each tool call to stderr so the operator can audit the agent."""
    typer.echo(f"tool> {name} {json.dumps(arguments, default=str)[:200]}", err=True)


async def _repl(allow_writes: bool, trace: bool) -> None:
    """Run the interactive agent inside a single event loop."""
    typer.echo("vermeer-sync agent. Ask a question, or type 'exit'.")
    while True:
        try:
            line = (await asyncio.to_thread(input, "you> ")).strip()
        except (EOFError, KeyboardInterrupt):
            return
        if line.lower() in {"exit", "quit"}:
            return
        if not line:
            continue
        try:
            answer = await run_agent(
                line,
                allow_writes=allow_writes,
                on_tool=_trace_tool if trace else None,
            )
            typer.echo(f"agent> {answer}")
        except AgentError as error:
            typer.echo(f"agent error: {error}", err=True)


def register(app: typer.Typer) -> None:
    """Attach the agent command to the root app."""

    @app.command("agent")
    def agent_command(
        question: str = typer.Argument(
            "", help="Question to ask. Omit it to start an interactive session."
        ),
        allow_writes: bool = typer.Option(
            False, "--allow-writes", help="Allow the agent to call trigger_sync."
        ),
        model: str | None = typer.Option(
            None, "--model", help="Override AGENT_MODEL for this session."
        ),
        trace: bool = typer.Option(
            True, "--trace/--no-trace", help="Print each tool call to stderr."
        ),
    ) -> None:
        """Ask the agent about assets, sync runs, or failures."""
        settings = get_settings()
        if model:
            settings.agent_model = model
        try:
            if question:
                answer = asyncio.run(
                    run_agent(
                        question,
                        allow_writes=allow_writes,
                        on_tool=_trace_tool if trace else None,
                    )
                )
                typer.echo(answer)
            else:
                asyncio.run(_repl(allow_writes, trace))
        except AgentError as error:
            typer.echo(f"agent error: {error}", err=True)
            raise typer.Exit(code=1) from error
