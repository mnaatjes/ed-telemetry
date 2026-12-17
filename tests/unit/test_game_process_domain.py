"""Unit tests for pure game process lifecycle domain state machine."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from ed_telemetry.core.domain.game_process import (
    GameProcessSnapshot,
    GameProcessState,
    ProcessMatch,
    evaluate_process_transition,
)


def test_process_match_and_snapshot_validation_guards() -> None:
    """Domain entities enforce self-validation invariants via __post_init__."""
    with pytest.raises(ValueError, match="pid must be positive"):
        ProcessMatch(pid=0, process_name="EliteDangerous64.exe")

    with pytest.raises(ValueError, match="process_name must be non-empty"):
        ProcessMatch(pid=1234, process_name="   ")

    with pytest.raises(ValueError, match="inconsistent with state"):
        GameProcessSnapshot(state=GameProcessState.STOPPED, is_running=True)

    with pytest.raises(ValueError, match="pid must be positive"):
        GameProcessSnapshot(state=GameProcessState.RUNNING_ACTIVE, is_running=True, pid=0)


def test_stopped_to_running_active_to_idle_and_back_to_active() -> None:
    """Verify STOPPED -> RUNNING_ACTIVE -> RUNNING_IDLE -> RUNNING_ACTIVE transitions."""
    t0 = datetime(2026, 12, 17, 12, 0, 0, tzinfo=UTC)
    match = ProcessMatch(pid=4242, process_name="EliteDangerous64.exe")

    snap0 = GameProcessSnapshot.initial()
    assert snap0.state == GameProcessState.STOPPED
    assert not snap0.is_running

    # Launch detected with fresh telemetry
    snap1 = evaluate_process_transition(
        snap0,
        match,
        now_utc=t0,
        last_telemetry_utc=t0,
        shutdown_seen=False,
        idle_threshold_sec=300.0,
    )
    assert snap1.state == GameProcessState.RUNNING_ACTIVE
    assert snap1.is_running is True
    assert snap1.pid == 4242
    assert snap1.process_name == "EliteDangerous64.exe"
    assert snap1.started_at_utc == t0.isoformat()
    assert snap1.exit_reason is None

    # 305 seconds without telemetry -> RUNNING_IDLE
    t_idle = t0 + timedelta(seconds=305)
    snap2 = evaluate_process_transition(
        snap1,
        match,
        now_utc=t_idle,
        last_telemetry_utc=t0,
        shutdown_seen=False,
        idle_threshold_sec=300.0,
    )
    assert snap2.state == GameProcessState.RUNNING_IDLE
    assert snap2.is_running is True
    assert snap2.started_at_utc == t0.isoformat()

    # New telemetry arrives -> returns to RUNNING_ACTIVE
    t_resume = t_idle + timedelta(seconds=5)
    snap3 = evaluate_process_transition(
        snap2,
        match,
        now_utc=t_resume,
        last_telemetry_utc=t_resume,
        shutdown_seen=False,
        idle_threshold_sec=300.0,
    )
    assert snap3.state == GameProcessState.RUNNING_ACTIVE
    assert snap3.is_running is True


def test_running_to_stopped_clean_when_shutdown_seen() -> None:
    """Verify RUNNING_ACTIVE -> STOPPED_CLEAN when journal Shutdown event was observed."""
    t0 = datetime(2026, 12, 17, 12, 0, 0, tzinfo=UTC)
    running = evaluate_process_transition(
        GameProcessSnapshot.initial(),
        ProcessMatch(pid=4242, process_name="EliteDangerous64.exe"),
        now_utc=t0,
        last_telemetry_utc=t0,
        shutdown_seen=False,
    )

    t1 = t0 + timedelta(seconds=10)
    stopped = evaluate_process_transition(
        running,
        None,
        now_utc=t1,
        last_telemetry_utc=t1,
        shutdown_seen=True,
    )
    assert stopped.state == GameProcessState.STOPPED_CLEAN
    assert stopped.is_running is False
    assert stopped.pid is None
    assert stopped.exit_reason == "clean_shutdown"

    # Subsequent poll while still stopped preserves STOPPED_CLEAN
    stopped_again = evaluate_process_transition(
        stopped,
        None,
        now_utc=t1 + timedelta(seconds=3),
        last_telemetry_utc=t1,
        shutdown_seen=True,
    )
    assert stopped_again.state == GameProcessState.STOPPED_CLEAN
    assert stopped_again.exit_reason == "clean_shutdown"


def test_running_to_stopped_crash_or_kill_when_shutdown_absent() -> None:
    """Verify RUNNING_ACTIVE -> STOPPED_CRASH_OR_KILL when process vanishes without Shutdown."""
    t0 = datetime(2026, 12, 17, 12, 0, 0, tzinfo=UTC)
    running = evaluate_process_transition(
        GameProcessSnapshot.initial(),
        ProcessMatch(pid=4242, process_name="EliteDangerous64.exe"),
        now_utc=t0,
        last_telemetry_utc=t0,
        shutdown_seen=False,
    )

    t1 = t0 + timedelta(seconds=10)
    crashed = evaluate_process_transition(
        running,
        None,
        now_utc=t1,
        last_telemetry_utc=t0,
        shutdown_seen=False,
    )
    assert crashed.state == GameProcessState.STOPPED_CRASH_OR_KILL
    assert crashed.is_running is False
    assert crashed.pid is None
    assert crashed.exit_reason == "crash_or_force_kill"


def test_stale_shutdown_from_previous_session_is_classified_as_crash_or_kill() -> None:
    """A Shutdown event older than started_at_utc belongs to a prior session and must not mask a crash/kill."""
    prev_shutdown_ts = datetime(2026, 12, 17, 11, 55, 0, tzinfo=UTC)
    relaunch_ts = datetime(2026, 12, 17, 12, 0, 0, tzinfo=UTC)

    running = evaluate_process_transition(
        GameProcessSnapshot.initial(),
        ProcessMatch(pid=9001, process_name="EliteDangerous64.exe"),
        now_utc=relaunch_ts,
        last_telemetry_utc=prev_shutdown_ts,
        shutdown_seen=True,
    )
    assert running.is_running is True
    assert running.started_at_utc == relaunch_ts.isoformat()

    # Force-kill 5s after launch, before the new session writes any journal events
    killed = evaluate_process_transition(
        running,
        None,
        now_utc=relaunch_ts + timedelta(seconds=5),
        last_telemetry_utc=prev_shutdown_ts,
        shutdown_seen=True,
    )
    assert killed.state == GameProcessState.STOPPED_CRASH_OR_KILL
    assert killed.is_running is False
    assert killed.exit_reason == "crash_or_force_kill"
