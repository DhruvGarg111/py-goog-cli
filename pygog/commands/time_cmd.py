"""Time CLI commands."""

from __future__ import annotations

import zoneinfo
from datetime import UTC, datetime

import typer
from rich.console import Console

from pygog.config import get_config

app = typer.Typer(no_args_is_help=True)
console = Console()


@app.command("now")
def now_cmd(
    timezone: str | None = typer.Option(
        None,
        "--timezone",
        "-tz",
        help="Timezone (IANA name, 'UTC', or 'local')",
    ),
):
    """Display current time."""
    config = get_config()
    tz_name = timezone or config.timezone or "local"

    utc_now = datetime.now(UTC)

    if tz_name.casefold() == "local":
        local_now = utc_now.astimezone()
        local_str = local_now.strftime("%Y-%m-%d %H:%M:%S %Z")
        console.print(f"Local: {local_str}")
    elif tz_name.upper() == "UTC":
        utc_str = utc_now.strftime("%Y-%m-%d %H:%M:%S UTC")
        console.print(f"UTC: {utc_str}")
    else:
        try:
            tz = zoneinfo.ZoneInfo(tz_name)
        except (zoneinfo.ZoneInfoNotFoundError, ValueError):
            console.print(f"[red]Unknown timezone:[/red] {tz_name}")
            raise typer.Exit(1)
        tz_now = utc_now.astimezone(tz)
        tz_str = tz_now.strftime("%Y-%m-%d %H:%M:%S %Z")
        console.print(f"{tz_name}: {tz_str}")

    if tz_name.upper() != "UTC":
        console.print(f"UTC: {utc_now.strftime('%Y-%m-%d %H:%M:%S')}")
