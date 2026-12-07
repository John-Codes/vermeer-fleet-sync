"""`vermeer-sync faults` command."""

import typer
from rich.console import Console
from rich.table import Table

from vermeer_sync.cli.common import echo_json, format_dt, run
from vermeer_sync.db import fault_codes as fault_repo
from vermeer_sync.db.mongo import ensure_indexes

console = Console()


def register(app: typer.Typer) -> None:
    """Attach the faults command to the root app."""

    @app.command("faults")
    def faults_command(
        query: str = typer.Argument(None, help="Filter by asset, model, code, or description."),
        asset_id: str = typer.Option(None, "--asset-id", help="Exact asset id (VIN or serial:<n>)."),
        limit: int = typer.Option(50, "--limit", "-n", min=1, max=200),
        as_json: bool = typer.Option(False, "--json", help="Print fault codes as JSON."),
    ) -> None:
        """List stored fault codes for fleet assets."""
        rows = run(_load(query, asset_id, limit))
        if as_json:
            echo_json(rows)
            return
        if not rows:
            typer.echo("no fault codes stored")
            return
        table = Table()
        for col in ("asset", "model", "code", "severity", "last seen", "description"):
            table.add_column(col, overflow="fold")
        for row in rows:
            table.add_row(
                str(row.get("asset_name") or row.get("asset_id") or "-"),
                str(row.get("model") or "-"),
                str(row.get("code_identifier") or "-"),
                str(row.get("severity") or "-"),
                format_dt(row.get("last_seen_at")),
                str(row.get("description") or "null (not provided by API)"),
            )
        console.print(table)


async def _load(query: str | None, asset_id: str | None, limit: int) -> list[dict]:
    """Ensure indexes exist, then load fault codes."""
    await ensure_indexes()
    if asset_id:
        return await fault_repo.list_faults_for_asset(asset_id, limit)
    return await fault_repo.search_faults(query, limit)
