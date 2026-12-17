---
title: "ADR 0048: Per-Subscriber SSE Broadcast Fan-Out and Keepalive Socket Reaping"
status: "Accepted"
tags: ["adr", "architecture", "ed-telemetry", "sse", "streaming", "concurrency"]
created_at: "2026-12-17"
last_updated_at: "2026-12-17"
traceability:
  issues:
    - "https://github.com/mnaatjes/ed-telemetry/issues/121"
---

# ADR 0048: Per-Subscriber SSE Broadcast Fan-Out and Keepalive Socket Reaping

## 1. Context and Problem Statement

`BufferedQueueAdapter` previously maintained a single shared `queue.Queue` consumed by both point-in-time batch polling (`GET /api/v1/events/queue`) and live Server-Sent Events streaming (`GET /api/v1/events/stream`).

During live host verification of `GameProcessMonitor` (`v1.2.0` on `michael-desktop`, Issue `#121`), this single-queue competing-consumer design exposed two critical defects affecting **all** SSE topics (`telemetry.journal`, `telemetry.file_delta`, `telemetry.audit`, `telemetry.lifecycle`):

1. **Competing-Consumer Event Stealing:** When two or more SSE clients connect concurrently (e.g., `ed-event-client` and `ed-state-client`), each `poll()` call removes the event from the shared queue, causing clients to steal events from one another.
2. **Zombie Socket Event Loss & Slot Leaks:** Because `ThreadingHTTPServer` only detects a disconnected SSE client when attempting to write to `self.wfile` (`BrokenPipeError`), previously disconnected SSE threads stayed blocked in `poll()` until the next live event arrived—popping that event off the shared queue, failing on `BrokenPipeError`, and silently discarding it before active clients could receive it.

---

## 2. Decision

1. **Per-Subscriber Broadcast Fan-Out in `BufferedQueueAdapter`:**
   - Extend `EventQueuePort` with `subscribe_stream(timeout: float | None = 1.0) -> Iterator[TelemetryPayloadDTO | None]`.
   - `BufferedQueueAdapter` maintains a thread-safe set of per-subscriber bounded `queue.Queue` instances alongside its existing FIFO `self._queue`.
   - `BufferedQueueAdapter.send(payload)` enqueues into `self._queue` (preserving `GET /api/v1/events/queue` semantics untouched) **and** broadcasts a copy to every active subscriber queue (dropping oldest on an individual saturated subscriber so one slow client can never block the daemon or other subscribers).
   - `subscribe_stream()` registers a private queue on entry and removes it unconditionally in `finally:`.
2. **W3C-Compliant SSE Keepalive Comments (`: keepalive\n\n`):**
   - Extend `GetTelemetryStreamPort.stream_events(timeout: float | None = 1.0, keepalive_interval: float | None = None)` so `GetTelemetryStreamUseCase` yields a synthetic `TelemetryPayloadDTO(topic="telemetry.keepalive", ...)` when `keepalive_interval` seconds elapse without an event.
   - `TelemetryHttpHandler._handle_sse_stream()` passes `keepalive_interval=15.0` and writes the standard W3C SSE comment `: keepalive\n\n` (ignored by all compliant SSE clients) to flush the socket and reap dead clients within 15 seconds.

---

## 3. Consequences

### Positive
- Every concurrent SSE client receives 100% of live events across all topics (`telemetry.journal`, `telemetry.file_delta`, `telemetry.audit`, `telemetry.lifecycle`).
- Disconnected or slow clients can never steal events from active subscribers.
- Dead SSE sockets are reaped within 15 seconds, preventing `SSEConnectionTracker` (`max_sse_clients`) exhaustion.
- Zero external dependencies and 100% backward-compatible wire format.

### Neutral / Trade-offs
- Memory usage scales linearly with active SSE subscribers (`<= max_sse_clients`, default `16`), bounded per subscriber by `maxsize`.
