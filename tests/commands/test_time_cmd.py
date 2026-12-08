from __future__ import annotations

import re
import warnings
from datetime import UTC, datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from typer.testing import CliRunner

from pygog import cli
from pygog.commands import time_cmd

runner = CliRunner()
_ANSI_RE = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")


def _strip_ansi(text: str) -> str:
    return _ANSI_RE.sub("", text)


class _FixedDateTime:
    def __init__(self, utc_value: datetime, local_value: datetime | None = None):
        self._utc_value = utc_value
        self._local_value = local_value or utc_value

    def now(self, tz=None):
        assert tz is UTC
        utc_value = self._utc_value
        local_value = self._local_value

        class _Instant:
            def astimezone(self, target_tz=None):
                if target_tz is None:
                    return local_value
                return utc_value.astimezone(target_tz)

            def strftime(self, fmt: str) -> str:
                return utc_value.strftime(fmt)

        return _Instant()


def _invoke_now(args: list[str], *, configured_timezone: str | None = None):
    config = SimpleNamespace(
        resolve_account=lambda account: account,
        json_output=False,
        plain_output=False,
        color_mode="never",
        timezone=configured_timezone,
    )
    with (
        patch("pygog.cli.get_config", return_value=config),
        patch("pygog.commands.time_cmd.get_config", return_value=config),
        warnings.catch_warnings(record=True) as caught,
    ):
        warnings.simplefilter("error", DeprecationWarning)
        result = runner.invoke(cli.app, ["time", "now", *args])
    return result, caught


@pytest.mark.parametrize("tz_arg", ["UTC", "utc", "Utc"])
def test_time_now_utc_is_case_insensitive_and_avoids_duplicate_output(monkeypatch, tz_arg):
    fixed_utc = datetime(2026, 12, 8, 10, 15, 30, tzinfo=UTC)
    monkeypatch.setattr(time_cmd, "datetime", _FixedDateTime(fixed_utc))

    result, caught = _invoke_now(["--timezone", tz_arg])

    assert result.exit_code == 0, _strip_ansi(result.output)
    assert caught == []
    lines = _strip_ansi(result.stdout).strip().splitlines()
    assert lines == ["UTC: 2026-12-08 10:15:30 UTC"]


@pytest.mark.parametrize("tz_arg", [None, "local", "LOCAL"])
def test_time_now_local_includes_timezone_name_and_utc(monkeypatch, tz_arg):
    fixed_utc = datetime(2026, 12, 8, 10, 15, 30, tzinfo=UTC)
    fixed_local = datetime(
        2026,
        12,
        8,
        15,
        45,
        30,
        tzinfo=timezone(timedelta(hours=5, minutes=30), "IST"),
    )
    monkeypatch.setattr(time_cmd, "datetime", _FixedDateTime(fixed_utc, fixed_local))

    args = [] if tz_arg is None else ["--timezone", tz_arg]
    result, caught = _invoke_now(args)

    assert result.exit_code == 0, _strip_ansi(result.output)
    assert caught == []
    lines = _strip_ansi(result.stdout).strip().splitlines()
    assert lines == [
        "Local: 2026-12-08 15:45:30 IST",
        "UTC: 2026-12-08 10:15:30",
    ]


def test_time_now_iana_timezone_displays_zone_time_and_utc(monkeypatch):
    fixed_utc = datetime(2026, 12, 8, 10, 15, 30, tzinfo=UTC)
    monkeypatch.setattr(time_cmd, "datetime", _FixedDateTime(fixed_utc))

    result, caught = _invoke_now(["--timezone", "Asia/Kolkata"])

    assert result.exit_code == 0, _strip_ansi(result.output)
    assert caught == []
    lines = _strip_ansi(result.stdout).strip().splitlines()
    assert lines == [
        "Asia/Kolkata: 2026-12-08 15:45:30 IST",
        "UTC: 2026-12-08 10:15:30",
    ]


def test_time_now_uses_configured_timezone_when_option_is_omitted(monkeypatch):
    fixed_utc = datetime(2026, 12, 8, 10, 15, 30, tzinfo=UTC)
    monkeypatch.setattr(time_cmd, "datetime", _FixedDateTime(fixed_utc))

    result, caught = _invoke_now([], configured_timezone="utc")

    assert result.exit_code == 0, _strip_ansi(result.output)
    assert caught == []
    lines = _strip_ansi(result.stdout).strip().splitlines()
    assert lines == ["UTC: 2026-12-08 10:15:30 UTC"]


@pytest.mark.parametrize("bad_tz", ["Invalid/Zone", "../etc/passwd", "Mars/Olympus_Mons"])
def test_time_now_rejects_unknown_or_invalid_timezone(bad_tz):
    result, caught = _invoke_now(["--timezone", bad_tz])

    assert result.exit_code == 1
    assert caught == []
    output = _strip_ansi(result.output)
    assert f"Unknown timezone: {bad_tz}" in output


def test_time_now_real_clock_runs_without_deprecation_warning():
    for args in ([], ["--timezone", "UTC"], ["--timezone", "utc"], ["--timezone", "Asia/Kolkata"]):
        result, caught = _invoke_now(args)
        assert result.exit_code == 0, _strip_ansi(result.output)
        assert caught == []
        assert "UTC:" in _strip_ansi(result.stdout)
