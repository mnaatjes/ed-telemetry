"""Pure domain state machine and value objects for Elite Dangerous OS process monitoring."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class GameProcessState(StrEnum):
    """Canonical lifecycle state of the Elite Dangerous game client process."""

    STOPPED = "STOPPED"
    RUNNING_ACTIVE = "RUNNING_ACTIVE"
    RUNNING_IDLE = "RUNNING_IDLE"
    STOPPED_CLEAN = "STOPPED_CLEAN"
    STOPPED_CRASH_OR_KILL = "STOPPED_CRASH_OR_KILL"


@dataclass(frozen=True, slots=True)
class ProcessMatch:
    """Immutable match describing a detected OS process."""

    pid: int
    process_name: str
    started_at_utc: str | None = None

    def __post_init__(self) -> None:
        if self.pid <= 0:
            raise ValueError(f"ProcessMatch pid must be positive, got {self.pid}")
        if not self.process_name.strip():
            raise ValueError("ProcessMatch process_name must be non-empty")


@dataclass(frozen=True, slots=True)
class GameProcessSnapshot:
    """Immutable snapshot of the game client's OS process lifecycle state."""

    state: GameProcessState
    is_running: bool
    pid: int | None = None
    process_name: str | None = None
    started_at_utc: str | None = None
    last_telemetry_at_utc: str | None = None
    exit_reason: str | None = None

    def __post_init__(self) -> None:
        running_states = {GameProcessState.RUNNING_ACTIVE, GameProcessState.RUNNING_IDLE}
        expected_running = self.state in running_states
        if self.is_running != expected_running:
            raise ValueError(
                f"GameProcessSnapshot is_running={self.is_running} is inconsistent with state={self.state}"
            )
        if self.pid is not None and self.pid <= 0:
            raise ValueError(f"GameProcessSnapshot pid must be positive when set, got {self.pid}")

    @classmethod
    def initial(cls) -> GameProcessSnapshot:
        """Create the initial STOPPED snapshot prior to any process detection."""
        return cls(state=GameProcessState.STOPPED, is_running=False)


def evaluate_process_transition(
    prev: GameProcessSnapshot,
    match: ProcessMatch | None,
    *,
    now_utc: datetime,
    last_telemetry_utc: datetime | None,
    shutdown_seen: bool,
    idle_threshold_sec: float = 300.0,
) -> GameProcessSnapshot:
    """Evaluate the next process lifecycle snapshot from the previous state and OS probe result."""
    last_telemetry_iso = (
        last_telemetry_utc.isoformat() if last_telemetry_utc is not None else prev.last_telemetry_at_utc
    )

    if match is not None:
        if last_telemetry_utc is not None and (now_utc - last_telemetry_utc).total_seconds() >= idle_threshold_sec:
            next_state = GameProcessState.RUNNING_IDLE
        else:
            next_state = GameProcessState.RUNNING_ACTIVE

        started_at = match.started_at_utc or (
            prev.started_at_utc if prev.is_running and prev.pid == match.pid else now_utc.isoformat()
        )
        return GameProcessSnapshot(
            state=next_state,
            is_running=True,
            pid=match.pid,
            process_name=match.process_name,
            started_at_utc=started_at,
            last_telemetry_at_utc=last_telemetry_iso,
            exit_reason=None,
        )

    if prev.is_running:
        clean_shutdown = shutdown_seen
        if clean_shutdown and prev.started_at_utc is not None and last_telemetry_utc is not None:
            try:
                started_dt = datetime.fromisoformat(prev.started_at_utc)
                if last_telemetry_utc < started_dt:
                    clean_shutdown = False
            except ValueError:
                pass

        if clean_shutdown:
            return GameProcessSnapshot(
                state=GameProcessState.STOPPED_CLEAN,
                is_running=False,
                pid=None,
                process_name=None,
                started_at_utc=None,
                last_telemetry_at_utc=last_telemetry_iso,
                exit_reason="clean_shutdown",
            )
        return GameProcessSnapshot(
            state=GameProcessState.STOPPED_CRASH_OR_KILL,
            is_running=False,
            pid=None,
            process_name=None,
            started_at_utc=None,
            last_telemetry_at_utc=last_telemetry_iso,
            exit_reason="crash_or_force_kill",
        )

    return GameProcessSnapshot(
        state=prev.state,
        is_running=False,
        pid=None,
        process_name=None,
        started_at_utc=None,
        last_telemetry_at_utc=last_telemetry_iso,
        exit_reason=prev.exit_reason,
    )
