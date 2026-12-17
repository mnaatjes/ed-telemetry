"""Thread-safe in-memory buffered queue adapter with per-subscriber SSE broadcast fan-out."""

from __future__ import annotations

import queue
import threading
from collections.abc import Iterator

from ed_telemetry.core.ports.driven.telemetry_driven_port import EgressPort, EventQueuePort
from ed_telemetry.core.ports.dto.telemetry_dto import TelemetryBatchDTO, TelemetryPayloadDTO


class BufferedQueueAdapter(EgressPort, EventQueuePort):
    """Thread-safe in-memory buffer decoupling telemetry ingestion from polling and SSE subscribers."""

    def __init__(self, maxsize: int = 10000) -> None:
        self._maxsize = maxsize
        self._queue: queue.Queue[TelemetryPayloadDTO] = queue.Queue(maxsize=maxsize if maxsize > 0 else 0)
        self._lock = threading.Lock()
        self._dropped_count = 0
        self._subscribers: set[queue.Queue[TelemetryPayloadDTO]] = set()

    def _enqueue_bounded(self, target_queue: queue.Queue[TelemetryPayloadDTO], payload: TelemetryPayloadDTO) -> bool:
        """Enqueue payload into target_queue, dropping oldest if saturated. Returns True if a drop occurred."""
        if self._maxsize <= 0:
            target_queue.put(payload)
            return False

        try:
            target_queue.put_nowait(payload)
            return False
        except queue.Full:
            dropped = False
            try:
                target_queue.get_nowait()
                dropped = True
            except queue.Empty:
                pass
            try:
                target_queue.put_nowait(payload)
            except queue.Full:
                dropped = True
            return dropped

    def send(self, payload: TelemetryPayloadDTO) -> None:
        """Enqueue into the shared FIFO polling buffer and broadcast to every active stream subscriber."""
        dropped = self._enqueue_bounded(self._queue, payload)
        with self._lock:
            if dropped:
                self._dropped_count += 1
            active_subscribers = list(self._subscribers)

        for subscriber_queue in active_subscribers:
            self._enqueue_bounded(subscriber_queue, payload)

    def poll(self, timeout: float | None = None) -> TelemetryPayloadDTO | None:
        """Poll a single telemetry payload from the FIFO queue, returning None on timeout."""
        try:
            return self._queue.get(block=timeout is not None and timeout > 0, timeout=timeout)
        except queue.Empty:
            return None

    def get_batch(self, limit: int = 100, timeout: float | None = None) -> TelemetryBatchDTO:
        """Extract a batch of telemetry payloads up to limit, waiting optionally on first event."""
        if limit <= 0:
            limit = 100

        events: list[TelemetryPayloadDTO] = []
        first = self.poll(timeout=timeout)
        if first is not None:
            events.append(first)

        # Drain remaining events without blocking up to limit
        while len(events) < limit:
            try:
                ev = self._queue.get_nowait()
                events.append(ev)
            except queue.Empty:
                break

        with self._lock:
            dropped = self._dropped_count

        return TelemetryBatchDTO(
            events=tuple(events),
            remaining_count=self._queue.qsize(),
            dropped_count=dropped,
        )

    def subscribe_stream(self, timeout: float | None = 1.0) -> Iterator[TelemetryPayloadDTO | None]:
        """Register an isolated per-subscriber queue and yield events (or None on timeout) until closed."""
        subscriber_queue: queue.Queue[TelemetryPayloadDTO] = queue.Queue(
            maxsize=self._maxsize if self._maxsize > 0 else 0
        )
        with self._lock:
            self._subscribers.add(subscriber_queue)
        try:
            block = timeout is not None and timeout > 0
            while True:
                try:
                    yield subscriber_queue.get(block=block, timeout=timeout)
                except queue.Empty:
                    yield None
        finally:
            with self._lock:
                self._subscribers.discard(subscriber_queue)

    def queue_size(self) -> int:
        """Return the current number of buffered events in the FIFO polling queue."""
        return self._queue.qsize()

    @property
    def subscriber_count(self) -> int:
        """Return the current number of active broadcast stream subscribers."""
        with self._lock:
            return len(self._subscribers)

    @property
    def dropped_count(self) -> int:
        """Return the number of dropped events due to buffer saturation."""
        with self._lock:
            return self._dropped_count
