"""`vermeer-sync errors` command."""

import typer
from rich.console import Console
from rich.table import Table

from vermeer_sync.cli.common import echo_json, format_dt, run
from vermeer_sync.db import exceptions as exceptions_repo
from vermeer_sync.db.mongo import ensure_indexes

console = Console()


def register(app: typer.Typer) -> None:
    """Attach the errors command to the root app."""

    @app.command("errors")
    def errors_command(
        limit: int = typer.Option(5, "--limit", "-n", min=1, max=100),
        as_json: bool = typer.Option(False, "--json", help="Print exceptions as JSON."),
        show_traceback: bool = typer.Option(
            False, "--traceback", help="Print the full traceback for each exception."
        ),
    ) -> None:
        """Show recent recorded exceptions."""
        found = run(_load(limit))
        if as_json:
            echo_json(found)
            return
        if not found:
            typer.echo("no exceptions recorded")
            return
        table = Table()
        for column in ("when", "stage", "run", "message"):
            table.add_column(column, overflow="fold")
        for item in found:
            table.add_row(
                format_dt(item.get("timestamp")),
                str(item.get("stage") or "-"),
                str(item.get("run_id") or "-")[:12],
                str(item.get("message") or "-"),
            )
        console.print(table)
        if show_traceback:
            for item in found:
                console.rule(str(item.get("exception_id")))
                console.print(item.get("traceback") or "(no traceback)")


async def _load(limit: int) -> list[dict]:
    """Ensure indexes exist, then load recent exceptions."""
    await ensure_indexes()
    return await exceptions_repo.list_recent_exceptions(limit)
