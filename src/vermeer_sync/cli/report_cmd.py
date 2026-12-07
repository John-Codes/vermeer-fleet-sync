"""`vermeer-sync report` command: daily fleet summary, locally or by email."""

import typer

from vermeer_sync.cli.common import echo_json, run
from vermeer_sync.db.mongo import ensure_indexes
from vermeer_sync.notify.daily_report import _sections, build_report, send_daily_report
from vermeer_sync.notify.report import compose


def register(app: typer.Typer) -> None:
    """Attach the report command to the root app."""

    @app.command("report")
    def report_command(
        email: bool = typer.Option(False, "--email", help="Send the report by email."),
        as_json: bool = typer.Option(False, "--json", help="Print report data as JSON."),
    ) -> None:
        """Show the daily fleet summary (last 24h of runs, gaps, faults)."""
        if email:
            outcome = run(_send())
            typer.echo(f"report email {outcome['ok'] and 'sent' or 'failed'} to {outcome['to']}")
            return
        data = run(_build())
        if as_json:
            echo_json(data)
            return
        summary = [
            f"assets: {data['assets']} | telemetry: {data['telemetry_assets']} | "
            f"not reporting: {data['not_reporting']}",
            f"fault codes: {data['fault_codes']} on {data['assets_with_faults']} assets",
            f"runs (24h): {data['runs_24h']} ({data['failed_runs_24h']} failed) | "
            f"exceptions: {data['exceptions_24h']}",
            f"gap fields by reason: {data['gap_reason_counts']}",
        ]
        typer.echo(compose(summary, _sections(data)))


async def _build() -> dict:
    await ensure_indexes()
    return await build_report()


async def _send() -> dict:
    await ensure_indexes()
    return await send_daily_report()
