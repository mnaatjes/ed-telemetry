"""Threaded background monitor polling OS game process state and emitting lifecycle transitions."""

from __future__ import annotations

import json
import logging
import threading
from collections.abc import Callable, Sequence
from datetime import UTC, datetime

from ....core.domain.game_process import (
    GameProcessSnapshot,
    evaluate_process_transition,
)
from ....core.ports.driven.process_probe_port import GameProcessStorePort, ProcessProbePort
from ....core.ports.driven.telemetry_driven_port import EgressPort, LifecyclePort
from ....core.ports.dto.telemetry_dto import TelemetryPayloadDTO

logger = logging.getLogger(__name__)

DEFAULT_TARGET_PROCESS_NAMES: tuple[str, ...] = ("EliteDangerous64.exe",)

TelemetryActivityProvider = Callable[[], tuple[datetime | None, bool]]


class GameProcessMonitorThread(GameProcessStorePort, LifecyclePort):
    """Background daemon polling OS process state and publishing transition-only lifecycle events."""

    def __init__(
        self,
        probe: ProcessProbePort,
        egress: EgressPort | None = None,
        *,
        target_names: Sequence[str] = DEFAULT_TARGET_PROCESS_NAMES,
        poll_interval_sec: float = 3.0,
        idle_threshold_sec: float = 300.0,
        telemetry_activity_provider: TelemetryActivityProvider | None = None,
    ) -> None:
        self._probe = probe
        self._egress = egress
        self._target_names = tuple(target_names)
        self._poll_interval_sec = max(0.05, float(poll_interval_sec))
        self._idle_threshold_sec = float(idle_threshold_sec)
        self._telemetry_activity_provider = telemetry_activity_provider

        self._lock = threading.Lock()
        self._snapshot = GameProcessSnapshot.initial()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    @property
    def is_active(self) -> bool:
        """Return True while the monitor background thread is running."""
        return self._thread is not None and self._thread.is_alive()

    def get_snapshot(self) -> GameProcessSnapshot:
        """Return the latest thread-safe game process lifecycle snapshot."""
        with self._lock:
            return self._snapshot

    def start(self) -> None:
        """Start the background daemon polling loop."""
        if self.is_active:
            return
        self._stop_event.clear()
        # Perform an immediate initial probe so status is accurate before the first interval elapses.
        self.poll_once()
        self._thread = threading.Thread(
            target=self._run_loop,
            name="ed-game-process-monitor",
            daemon=True,
        )
        self._thread.start()

    def stop(self) -> None:
        """Signal the background polling loop to stop and wait briefly for thread exit."""
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None

    def poll_once(self, now_utc: datetime | None = None) -> GameProcessSnapshot:
        """Execute a single OS probe + state transition evaluation and publish if state changed."""
        current_time = now_utc or datetime.now(UTC)
        match = self._probe.find_process(self._target_names)

        last_telemetry_utc: datetime | None = None
        shutdown_seen = False
        if self._telemetry_activity_provider is not None:
            try:
                last_telemetry_utc, shutdown_seen = self._telemetry_activity_provider()
            except Exception as err:
                logger.debug("Telemetry activity provider failed during process poll: %s", err)

        with self._lock:
            prev_snapshot = self._snapshot
            new_snapshot = evaluate_process_transition(
                prev_snapshot,
                match,
                now_utc=current_time,
                last_telemetry_utc=last_telemetry_utc,
                shutdown_seen=shutdown_seen,
                idle_threshold_sec=self._idle_threshold_sec,
            )
            self._snapshot = new_snapshot

        if new_snapshot.state != prev_snapshot.state:
            self._publish_transition(prev_snapshot, new_snapshot, current_time)

        return new_snapshot

    def _run_loop(self) -> None:
        """Poll periodically until stop_event is set."""
        while not self._stop_event.wait(self._poll_interval_sec):
            try:
                self.poll_once()
            except Exception as err:
                logger.warning("GameProcessMonitor poll failed: %s", err)

    def _publish_transition(
        self,
        prev_snapshot: GameProcessSnapshot,
        new_snapshot: GameProcessSnapshot,
        timestamp: datetime,
    ) -> None:
        """Publish a transition-only telemetry.lifecycle payload to the egress bus."""
        if self._egress is None:
            return

        event_dict = {
            "event": "GameProcessStateChanged",
            "timestamp": timestamp.isoformat(),
            "state": new_snapshot.state.value,
            "previous_state": prev_snapshot.state.value,
            "is_running": new_snapshot.is_running,
            "pid": new_snapshot.pid,
            "process_name": new_snapshot.process_name,
            "started_at_utc": new_snapshot.started_at_utc,
            "last_telemetry_at_utc": new_snapshot.last_telemetry_at_utc,
            "exit_reason": new_snapshot.exit_reason,
        }
        payload = TelemetryPayloadDTO(
            topic="telemetry.lifecycle",
            timestamp=timestamp,
            payload_bytes=json.dumps(event_dict).encode("utf-8"),
            metadata=(
                ("event", "GameProcessStateChanged"),
                ("state", new_snapshot.state.value),
            ),
        )
        try:
            self._egress.send(payload)
        except Exception as err:
            logger.warning("Failed to publish telemetry.lifecycle transition: %s", err)
