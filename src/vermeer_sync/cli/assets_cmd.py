"""`vermeer-sync assets` command."""

import typer
from rich.console import Console
from rich.table import Table

from vermeer_sync.cli.common import echo_json, format_dt, run
from vermeer_sync.db import assets as assets_repo
from vermeer_sync.db.mongo import ensure_indexes

console = Console()


def _location(asset: dict) -> str:
    """Format an asset location as lat,lon or a dash."""
    loc = asset.get("location") or {}
    lat, lon = loc.get("latitude"), loc.get("longitude")
    if lat is None or lon is None:
        return "-"
    return f"{lat:.4f},{lon:.4f}"


def _table(assets: list[dict]) -> Table:
    """Build a compact table for asset search results."""
    table = Table(show_lines=False)
    for column in ("name", "model", "hours", "location", "last report", "reporting"):
        table.add_column(column, overflow="fold")
    for asset in assets:
        reporting = "no" if asset.get("not_reporting") else "yes"
        table.add_row(
            str(asset.get("name") or "-"),
            str(asset.get("model") or "-"),
            f"{asset['engine_hours']:.1f}" if asset.get("engine_hours") is not None else "-",
            _location(asset),
            format_dt(asset.get("last_report_at")),
            reporting,
        )
    return table


def register(app: typer.Typer) -> None:
    """Attach the assets command to the root app."""

    @app.command("assets")
    def assets_command(
        query: str | None = typer.Argument(
            None, help="Case-insensitive text to match against name, VIN, serial, make, model."
        ),
        limit: int = typer.Option(20, "--limit", "-n", min=1, max=200),
        not_reporting: bool | None = typer.Option(
            None, "--not-reporting/--reporting",
            help="Filter by reporting state: registered assets with silent telemetry.",
        ),
        as_json: bool = typer.Option(False, "--json", help="Print assets as JSON."),
    ) -> None:
        """List or search the stored assets."""
        found = run(_search(query, limit, not_reporting))
        if as_json:
            echo_json(found)
            return
        if not found:
            typer.echo("no assets matched")
            return
        console.print(_table(found))
        typer.echo(f"{len(found)} asset(s)")


async def _search(query: str | None, limit: int, not_reporting: bool | None) -> list[dict]:
    """Ensure indexes exist, then run the search."""
    await ensure_indexes()
    return await assets_repo.search_assets(query, limit, not_reporting)
