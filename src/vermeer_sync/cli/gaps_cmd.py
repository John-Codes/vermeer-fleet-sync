"""`vermeer-sync gaps` command: list null fields with their reasons."""

import typer
from rich.console import Console
from rich.table import Table

from vermeer_sync.cli.common import echo_json, run
from vermeer_sync.db import gaps as gaps_repo
from vermeer_sync.db.mongo import ensure_indexes

console = Console()


def register(app: typer.Typer) -> None:
    """Attach the gaps command to the root app."""

    @app.command("gaps")
    def gaps_command(
        asset_id: str = typer.Option(None, "--asset-id", help="Exact asset id (VIN or serial:<n>)."),
        limit: int = typer.Option(100, "--limit", "-n", min=1, max=200),
        as_json: bool = typer.Option(False, "--json", help="Print gaps as JSON."),
    ) -> None:
        """List every null measurement field and why it is null."""
        rows = run(_load(asset_id, limit))
        if as_json:
            echo_json(rows)
            return
        if not rows:
            typer.echo("no data gaps stored")
            return
        table = Table(show_lines=False)
        for column in ("asset", "model", "null field", "reason"):
            table.add_column(column, overflow="fold")
        for asset in rows:
            for field, reason in (asset.get("data_gaps") or {}).items():
                table.add_row(
                    str(asset.get("name") or asset.get("asset_id") or "-"),
                    str(asset.get("model") or "-"),
                    field,
                    reason,
                )
        console.print(table)
        typer.echo(f"{len(rows)} asset(s) with gaps")


async def _load(asset_id: str | None, limit: int) -> list[dict]:
    """Ensure indexes exist, then load gap documents."""
    await ensure_indexes()
    return await gaps_repo.list_gap_assets(asset_id, limit)
