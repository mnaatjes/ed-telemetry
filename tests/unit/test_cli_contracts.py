"""CLI behavioral contract tests for ed-telemetry (RFC 0031)."""

from __future__ import annotations

import io
import json
from dataclasses import dataclass
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from ed_telemetry.adapters.driving.cli.main import CliTelemetryAdapter


@dataclass
class _FakeWatcherStatus:
    is_active: bool = True
    monitored_directory: str | None = "/tmp/journals"
    active_journal: str | None = "Journal.log"


def _make_adapter() -> CliTelemetryAdapter:
    watcher_port = MagicMock()
    watcher_port.get_status.return_value = _FakeWatcherStatus()
    return CliTelemetryAdapter(
        watcher_status_port=watcher_port,
        game_status_port=MagicMock(),
        find_events_port=MagicMock(),
        process_stream_port=MagicMock(),
        http_api_adapter=SimpleNamespace(host="127.0.0.1", port=8080, api_key=None),
    )


def test_bare_verbose_flag_prints_help_not_status(capsys: pytest.CaptureFixture[str]) -> None:
    """Bare `ed-telemetry -v` must print orientation help (CLI-01), not run status."""
    adapter = _make_adapter()
    code, payload = adapter.run(["-v"])
    out = capsys.readouterr().out
    assert code == 0
    assert payload == {}
    assert "usage: ed-telemetry" in out


def test_keyboard_interrupt_exits_130_without_traceback(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """SIGINT / KeyboardInterrupt must exit 130 cleanly without a Python traceback."""
    adapter = _make_adapter()
    with patch.object(adapter, "_handle_status", side_effect=KeyboardInterrupt):
        code, payload = adapter.run(["status"])
    captured = capsys.readouterr()
    assert code == 130
    assert payload == {"status": "cancelled"}
    assert "Traceback" not in captured.err


def test_status_against_status_json_http_payload(capsys: pytest.CaptureFixture[str]) -> None:
    """`status` must derive monitored_directory from Status.json target_path when daemon is online."""
    adapter = _make_adapter()
    fake_http_payload = json.dumps(
        {
            "exists": True,
            "target_path": "/home/user/.steam/Elite Dangerous/Status.json",
            "is_live_session": True,
        }
    ).encode("utf-8")

    fake_resp = MagicMock()
    fake_resp.__enter__.return_value = io.BytesIO(fake_http_payload)
    fake_resp.__exit__.return_value = False

    with (
        patch("ed_telemetry.adapters.driving.cli.main._probe_daemon", return_value=True),
        patch("urllib.request.urlopen", return_value=fake_resp),
    ):
        code, payload = adapter.run(["status"])

    out = capsys.readouterr().out
    assert code == 0
    assert payload["is_active"] is True
    assert "Not Found" not in out
    assert "Watcher State: Active" in out


def test_logs_empty_state_message(capsys: pytest.CaptureFixture[str]) -> None:
    """`logs` with 0 records from daemon must print a clean empty-state message."""
    adapter = _make_adapter()
    fake_http_payload = json.dumps({"records": []}).encode("utf-8")
    fake_resp = MagicMock()
    fake_resp.__enter__.return_value = io.BytesIO(fake_http_payload)
    fake_resp.__exit__.return_value = False

    with (
        patch("ed_telemetry.adapters.driving.cli.main._probe_daemon", return_value=True),
        patch("urllib.request.urlopen", return_value=fake_resp),
    ):
        code, _ = adapter.run(["logs", "--limit", "10"])

    out = capsys.readouterr().out
    assert code == 0
    assert "No diagnostic logs recorded." in out
