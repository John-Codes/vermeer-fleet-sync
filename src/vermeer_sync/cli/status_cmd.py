"""`vermeer-sync status` command."""

import typer

from vermeer_sync.cli.common import echo_json, format_dt, run
from vermeer_sync.config import get_settings
from vermeer_sync.db import assets as assets_repo
from vermeer_sync.db import exceptions as exceptions_repo
from vermeer_sync.db import sync_runs
from vermeer_sync.db.mongo import ensure_indexes


async def _collect() -> dict:
    """Gather the latest run and the headline counts."""
    await ensure_indexes()
    return {
        "database": get_settings().mongo_db,
        "latest_run": await sync_runs.latest_run(),
        "asset_count": await assets_repo.count_assets(),
        "telemetry_asset_count": await assets_repo.count_telemetry_assets(),
        "not_reporting_asset_count": await assets_repo.count_not_reporting_assets(),
        "exception_count_24h": await exceptions_repo.count_since(24),
        "failed_runs_today": await sync_runs.count_failed_runs_since_start_of_day(),
        "run_count": await sync_runs.count_runs(),
    }


def register(app: typer.Typer) -> None:
    """Attach the status command to the root app."""

    @app.command("status")
    def status_command(
        as_json: bool = typer.Option(False, "--json", help="Print status as JSON."),
    ) -> None:
        """Show the latest sync run, asset counts, and recent exceptions."""
        status = run(_collect())
        if as_json:
            echo_json(status)
            return
        latest = status["latest_run"]
        typer.echo(f"database:            {status['database']}")
        typer.echo(f"assets:              {status['asset_count']}")
        typer.echo(f"telemetry assets:    {status['telemetry_asset_count']}")
        typer.echo(f"not reporting:       {status['not_reporting_asset_count']}")
        typer.echo(f"sync runs:           {status['run_count']}")
        typer.echo(f"failed runs today:   {status['failed_runs_today']}")
        typer.echo(f"exceptions (24h):    {status['exception_count_24h']}")
        if latest:
            typer.echo(
                f"last run:            {latest['status']} "
                f"({format_dt(latest.get('started_at'))}, "
                f"{latest.get('asset_count', 0)} assets)"
            )
            if latest.get("error_summary"):
                typer.echo(f"last error:          {latest['error_summary']}")
        else:
            typer.echo("last run:            never")
