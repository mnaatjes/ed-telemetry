"""Use case for streaming real-time telemetry events via per-subscriber broadcast fan-out."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime

from ..ports.driven.telemetry_driven_port import EventQueuePort
from ..ports.driving.telemetry_port import GetTelemetryStreamPort, TelemetryPayloadDTO


class GetTelemetryStreamUseCase(GetTelemetryStreamPort):
    """Stateless interactor yielding live telemetry events from an isolated subscriber stream."""

    def __init__(self, queue: EventQueuePort) -> None:
        self._queue = queue

    def stream_events(
        self,
        timeout: float | None = 1.0,
        keepalive_interval: float | None = None,
    ) -> Iterator[TelemetryPayloadDTO]:
        """Yield live telemetry payloads and optional keepalive frames as they arrive."""
        last_emit = datetime.now(UTC)
        for ev in self._queue.subscribe_stream(timeout=timeout):
            if ev is not None:
                last_emit = datetime.now(UTC)
                yield ev
            elif keepalive_interval is not None and keepalive_interval > 0:
                now = datetime.now(UTC)
                if (now - last_emit).total_seconds() >= keepalive_interval:
                    last_emit = now
                    yield TelemetryPayloadDTO(
                        topic="telemetry.keepalive",
                        timestamp=now,
                        payload_bytes=b"",
                    )
