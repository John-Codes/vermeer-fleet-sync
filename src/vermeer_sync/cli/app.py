"""Typer entrypoint for the `vermeer-sync` command."""

import typer

from vermeer_sync.cli import (
    assets_cmd,
    errors_cmd,
    faults_cmd,
    gaps_cmd,
    probe_cmd,
    report_cmd,
    samsara_cmd,
    status_cmd,
    sync_cmd,
    tools_cmd,
)
from vermeer_sync.config import get_settings
from vermeer_sync.logging_setup import configure_logging

app = typer.Typer(
    help="Sync Vermeer fleet assets into MongoDB and query them.",
    no_args_is_help=True,
    add_completion=False,
)

for command_module in (
    sync_cmd, status_cmd, assets_cmd, faults_cmd, gaps_cmd, errors_cmd, probe_cmd, report_cmd, samsara_cmd, tools_cmd,
):
    command_module.register(app)


def main() -> None:
    """Console entrypoint for `vermeer-sync`."""
    configure_logging(get_settings().log_level)
    app()


if __name__ == "__main__":
    main()
