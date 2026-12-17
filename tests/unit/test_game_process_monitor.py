"""Unit and HTTP integration tests for GameProcessMonitorThread and /api/v1/system/game-process."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from datetime import UTC, datetime, timedelta

import pytest

from ed_telemetry.adapters.driven.process.monitor import GameProcessMonitorThread
from ed_telemetry.adapters.driving.api.server import HttpApiAdapter
from ed_telemetry.core.domain.game_process import GameProcessState, ProcessMatch
from ed_telemetry.core.ports.dto.telemetry_dto import TelemetryPayloadDTO
from ed_telemetry.core.use_cases.get_game_process_status import GetGameProcessStatusUseCase
from tests.doubles.fake_adapters import FakeEgressAdapter
from tests.doubles.fake_process_probe import FakeProcessProbeAdapter


def test_monitor_emits_transition_only_lifecycle_events() -> None:
    """GameProcessMonitorThread publishes telemetry.lifecycle only on state changes."""
    probe = FakeProcessProbeAdapter(match=None)
    egress = FakeEgressAdapter()

    last_ts: datetime | None = None
    shutdown_seen = False

    monitor = GameProcessMonitorThread(
        probe=probe,
        egress=egress,
        poll_interval_sec=0.05,
        idle_threshold_sec=300.0,
        telemetry_activity_provider=lambda: (last_ts, shutdown_seen),
    )

    t0 = datetime(2026, 12, 17, 13, 0, 0, tzinfo=UTC)

    # Initial STOPPED -> STOPPED: zero events emitted
    snap = monitor.poll_once(now_utc=t0)
    assert snap.state == GameProcessState.STOPPED
    assert len(egress.sent_payloads) == 0

    # Game launches -> STOPPED -> RUNNING_ACTIVE (1 event)
    probe.match = ProcessMatch(pid=7777, process_name="EliteDangerous64.exe")
    last_ts = t0
    snap = monitor.poll_once(now_utc=t0 + timedelta(seconds=3))
    assert snap.state == GameProcessState.RUNNING_ACTIVE
    assert len(egress.sent_payloads) == 1

    # Steady state RUNNING_ACTIVE -> RUNNING_ACTIVE (still 1 event, zero duplicates)
    snap = monitor.poll_once(now_utc=t0 + timedelta(seconds=6))
    assert snap.state == GameProcessState.RUNNING_ACTIVE
    assert len(egress.sent_payloads) == 1

    # Force-kill -> RUNNING_ACTIVE -> STOPPED_CRASH_OR_KILL (2nd event)
    probe.match = None
    shutdown_seen = False
    snap = monitor.poll_once(now_utc=t0 + timedelta(seconds=9))
    assert snap.state == GameProcessState.STOPPED_CRASH_OR_KILL
    assert len(egress.sent_payloads) == 2

    payload: TelemetryPayloadDTO = egress.sent_payloads[1]
    assert payload.topic == "telemetry.lifecycle"
    body = json.loads(payload.payload_bytes.decode("utf-8"))
    assert body["event"] == "GameProcessStateChanged"
    assert body["state"] == "STOPPED_CRASH_OR_KILL"
    assert body["previous_state"] == "RUNNING_ACTIVE"
    assert body["is_running"] is False
    assert body["exit_reason"] == "crash_or_force_kill"


def test_http_game_process_endpoint_requires_auth_and_returns_snapshot() -> None:
    """GET /api/v1/system/game-process enforces API key auth and returns current process DTO."""
    probe = FakeProcessProbeAdapter(match=ProcessMatch(pid=8888, process_name="EliteDangerous64.exe"))
    monitor = GameProcessMonitorThread(probe=probe, egress=None)
    monitor.poll_once(now_utc=datetime(2026, 12, 17, 14, 0, 0, tzinfo=UTC))

    use_case = GetGameProcessStatusUseCase(store=monitor)
    server = HttpApiAdapter(
        host="127.0.0.1",
        port=0,
        api_key="test-secret-key",
        game_process_status_port=use_case,
    )
    server.start()
    try:
        url = f"http://127.0.0.1:{server.port}/api/v1/system/game-process"

        # 1. Missing API key -> 401 Unauthorized
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            urllib.request.urlopen(url, timeout=2.0)
        assert exc_info.value.code == 401

        # 2. Valid Bearer token -> 200 OK with expected headers & payload
        req = urllib.request.Request(url, headers={"Authorization": "Bearer test-secret-key"})
        with urllib.request.urlopen(req, timeout=2.0) as resp:
            assert resp.status == 200
            assert resp.headers.get("X-Telemetry-Source") == "process-monitor"
            assert resp.headers.get("X-Telemetry-Plane") == "system"
            data = json.loads(resp.read().decode("utf-8"))
            assert data["state"] == "RUNNING_ACTIVE"
            assert data["is_running"] is True
            assert data["pid"] == 8888
            assert data["process_name"] == "EliteDangerous64.exe"
            assert data["exit_reason"] is None
    finally:
        server.stop()


def test_http_game_process_endpoint_returns_503_when_unconfigured() -> None:
    """GET /api/v1/system/game-process returns 503 Problem Details if port is not wired."""
    server = HttpApiAdapter(
        host="127.0.0.1",
        port=0,
        api_key="test-secret-key",
        game_process_status_port=None,
    )
    server.start()
    try:
        url = f"http://127.0.0.1:{server.port}/api/v1/system/game-process"
        req = urllib.request.Request(url, headers={"Authorization": "Bearer test-secret-key"})
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            urllib.request.urlopen(req, timeout=2.0)
        assert exc_info.value.code == 503
    finally:
        server.stop()
