"""`vermeer-sync sync` command."""

import typer
from rich.console import Console

from vermeer_sync.cli.common import echo_json, run
from vermeer_sync.sync.runner import run_sync

console = Console()


def register(app: typer.Typer) -> None:
    """Attach the sync command to the root app."""

    @app.command("sync")
    def sync_command(
        dry_run: bool = typer.Option(
            False, "--dry-run", help="Fetch and normalize without writing assets."
        ),
        telemetry_only: bool = typer.Option(
            False, "--telemetry-only", help="Only sync assets that report telemetry."
        ),
        as_json: bool = typer.Option(False, "--json", help="Print the result as JSON."),
    ) -> None:
        """Pull the Vermeer fleet and upsert assets into MongoDB."""
        result = run(
            run_sync(trigger="cli", telemetry_only=telemetry_only, dry_run=dry_run)
        )
        if as_json:
            echo_json(result.as_dict())
        else:
            color = "green" if result.status == "success" else "red"
            console.print(
                f"[{color}]sync {result.status}[/{color}] "
                f"run={result.run_id} assets={result.asset_count} "
                f"written={result.upserted_count}"
            )
            if result.error:
                console.print(f"[red]{result.error}[/red]")
        if result.status != "success":
            raise typer.Exit(code=1)
