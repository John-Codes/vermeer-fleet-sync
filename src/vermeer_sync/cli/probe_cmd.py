"""`vermeer-sync probe` command for inspecting raw API responses."""

import json
from pathlib import Path

import typer

from vermeer_sync.cli.common import run
from vermeer_sync.redaction import redact_text
from vermeer_sync.vermeer import inspect

HEADER_KEYS = ("content-type", "x-rate-limit-limit", "x-rate-limit-remaining")


def _summarize(body: str) -> str:
    """Return a short, readable summary of a JSON body or raw text."""
    try:
        parsed = json.loads(body)
    except ValueError:
        return body[:1500]
    if isinstance(parsed, dict):
        lines = [f"keys: {', '.join(parsed.keys())}"]
        for key, value in parsed.items():
            if isinstance(value, list):
                lines.append(f"{key}: list[{len(value)}]")
                if value and isinstance(value[0], dict):
                    lines.append(f"  first item keys: {', '.join(value[0].keys())}")
            else:
                lines.append(f"{key}: {str(value)[:120]}")
        return "\n".join(lines)
    return body[:1500]


async def _probe(path: str, accept: str | None, out: str | None, token_only: bool) -> None:
    """Call the configured path and print a redacted summary."""
    if token_only:
        typer.echo(f"token ok: {await inspect.token_preview()}")
        return
    status, headers, body = await inspect.probe(path, accept)
    typer.echo(f"HTTP {status}  {path}")
    for key in HEADER_KEYS:
        if key in headers:
            typer.echo(f"{key}: {headers[key]}")
    typer.echo(_summarize(redact_text(body)))
    if out:
        Path(out).write_text(redact_text(body), encoding="utf-8")
        typer.echo(f"wrote redacted body to {out}")


def register(app: typer.Typer) -> None:
    """Attach the probe command to the root app."""

    @app.command("probe")
    def probe_command(
        path: str = typer.Option("/health", "--path", help="API path to call."),
        accept: str | None = typer.Option(
            None, "--accept", help="Override the Accept header."
        ),
        out: str | None = typer.Option(None, "--out", help="Write the redacted body to a file."),
        token_only: bool = typer.Option(
            False, "--token-only", help="Only verify that a bearer token can be obtained."
        ),
    ) -> None:
        """Inspect a raw Vermeer API response without writing to MongoDB."""
        run(_probe(path, accept, out, token_only))
