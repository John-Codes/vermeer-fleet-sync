"""`vermeer-sync samsara` commands: preview, push (write-gated), status."""

import typer
from rich.console import Console
from rich.table import Table

from vermeer_sync.cli.common import echo_json, run
from vermeer_sync.db import samsara_links as links_repo
from vermeer_sync.db import sync_runs
from vermeer_sync.db.mongo import ensure_indexes
from vermeer_sync.samsara.bridge import brand_name, build_plan
from vermeer_sync.samsara.client import SamsaraClient
from vermeer_sync.samsara.push import run_push

console = Console()
samsara_app = typer.Typer(help="Samsara data bridge (additive only, never deletes).")


def register(app: typer.Typer) -> None:
    app.add_typer(samsara_app, name="samsara")


@samsara_app.command("preview")
def preview_command(
    as_json: bool = typer.Option(False, "--json", help="Print the plan as JSON."),
) -> None:
    """Read-only plan: what would be created/updated; deprecated stays untouched."""
    plan = run(_plan())
    if as_json:
        echo_json({
            "creates": [brand_name(v) for v in plan["creates"]],
            "updates": [brand_name(u["vermeer"]) for u in plan["updates"]],
            "deprecated_existing": plan["deprecated_existing"],
            "inventory_count": plan["inventory_count"],
        })
        return
    table = Table(show_lines=False)
    for column in ("action", "brand name", "note"):
        table.add_column(column, overflow="fold")
    for asset in plan["creates"]:
        note = "deprecated twin exists (untouched)" if asset["asset_id"] in plan["deprecated_existing"] else ""
        table.add_row("CREATE", brand_name(asset), note)
    for update in plan["updates"]:
        table.add_row("UPDATE (ours)", brand_name(update["vermeer"]), "")
    console.print(table)
    typer.echo(
        f"{len(plan['creates'])} create(s), {len(plan['updates'])} update(s), "
        f"{len(plan['deprecated_existing'])} deprecated twin(s) untouched"
    )


@samsara_app.command("push")
def push_command(
    allow_writes: bool = typer.Option(False, "--allow-writes", help="Required to write to Samsara."),
    limit: int = typer.Option(None, "--limit", min=1, help="Create at most N new assets."),
    asset_id: str = typer.Option(None, "--asset-id", help="Only this Vermeer asset id."),
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Create/update branded assets and ingest readings. Counts-only output."""
    if not allow_writes:
        typer.echo("push requires --allow-writes (use preview for a read-only plan)")
        raise typer.Exit(code=1)
    result = run(run_push(limit=limit, asset_id=asset_id))
    if as_json:
        echo_json(result)
    else:
        typer.echo(
            f"samsara push {result['status']} run={result['run_id']} "
            f"created={result['created']} updated={result['updated']} "
            f"readings={result['readings']} skipped={result['skipped']}"
        )
        if result.get("error"):
            typer.echo(f"error: {result['error']}")
        if result.get("readings_license"):
            typer.echo(f"readings license: {result['readings_license']}")
    if result["status"] != "success":
        raise typer.Exit(code=1)


@samsara_app.command("status")
def status_command(
    as_json: bool = typer.Option(False, "--json"),
) -> None:
    """Linked asset count and the latest bridge run."""
    data = run(_status())
    if as_json:
        echo_json(data)
        return
    typer.echo(f"linked assets: {data['linked_assets']}")
    latest = data["last_bridge_run"]
    if latest:
        typer.echo(f"last bridge run: {latest['status']} ({latest.get('started_at')})")
    else:
        typer.echo("last bridge run: never")


async def _plan() -> dict:
    await ensure_indexes()
    async with SamsaraClient() as client:
        return await build_plan(client)


async def _status() -> dict:
    await ensure_indexes()
    return {
        "linked_assets": await links_repo.count_links(),
        "last_bridge_run": await sync_runs.latest_run("samsara_bridge"),
    }
