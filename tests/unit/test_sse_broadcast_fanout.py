"""Unit and HTTP integration tests for per-subscriber SSE broadcast fan-out and keepalive reaping (ADR 0048)."""

from __future__ import annotations

import json
import threading
import time
import urllib.request
from datetime import UTC, datetime

from ed_telemetry.adapters.driven.egress.buffered_queue import BufferedQueueAdapter
from ed_telemetry.adapters.driving.api.server import HttpApiAdapter
from ed_telemetry.core.ports.dto.telemetry_dto import TelemetryPayloadDTO
from ed_telemetry.core.use_cases.get_telemetry_stream import GetTelemetryStreamUseCase


def test_buffered_queue_broadcasts_to_all_subscribers_and_cleans_up() -> None:
    """Every active subscriber receives its own copy of each sent event without stealing."""
    buf = BufferedQueueAdapter(maxsize=10)
    sub1 = buf.subscribe_stream(timeout=0.1)
    sub2 = buf.subscribe_stream(timeout=0.1)

    # Prime both generators so they register their subscriber queues
    assert next(sub1) is None
    assert next(sub2) is None
    assert buf.subscriber_count == 2

    event = TelemetryPayloadDTO(
        topic="telemetry.lifecycle",
        timestamp=datetime.now(UTC),
        payload_bytes=b'{"event":"GameProcessStateChanged","state":"RUNNING_ACTIVE"}',
    )
    buf.send(event)

    # Both subscribers AND the FIFO polling queue receive the event
    assert next(sub1) == event
    assert next(sub2) == event
    assert buf.poll(timeout=0.0) == event

    # Closing subscribers unregisters them cleanly
    sub1.close()
    sub2.close()
    assert buf.subscriber_count == 0


def test_http_sse_multi_client_fanout_and_disconnected_client_non_stealing() -> None:
    """Two concurrent SSE clients both receive lifecycle events even after a third client disconnects."""
    buf = BufferedQueueAdapter(maxsize=100)
    stream_uc = GetTelemetryStreamUseCase(queue=buf)
    server = HttpApiAdapter(
        host="127.0.0.1",
        port=0,
        api_key="fanout-secret",
        stream_events_port=stream_uc,
    )
    server.start()
    try:
        url = f"http://127.0.0.1:{server.port}/api/v1/events/stream"
        headers = {"Authorization": "Bearer fanout-secret"}

        # 1. Connect a client and immediately disconnect it (simulates stale/zombie client)
        stale_resp = urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=3.0)
        assert b'"connected"' in stale_resp.readline()
        stale_resp.close()

        # 2. Connect two active SSE clients concurrently
        received: dict[str, list[dict[str, object]]] = {"c1": [], "c2": []}
        ready = {"c1": threading.Event(), "c2": threading.Event()}
        got_event = {"c1": threading.Event(), "c2": threading.Event()}

        def _reader(name: str) -> None:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=5.0) as resp:
                for raw in resp:
                    line = raw.decode("utf-8").strip()
                    if not line.startswith("data: "):
                        continue
                    msg = json.loads(line[6:])
                    if msg.get("event") == "connected":
                        ready[name].set()
                        continue
                    received[name].append(msg)
                    got_event[name].set()
                    return

        t1 = threading.Thread(target=_reader, args=("c1",), daemon=True)
        t2 = threading.Thread(target=_reader, args=("c2",), daemon=True)
        t1.start()
        t2.start()

        assert ready["c1"].wait(timeout=3.0)
        assert ready["c2"].wait(timeout=3.0)
        # Allow server threads to enter subscribe_stream()
        time.sleep(0.1)

        # 3. Publish one telemetry.lifecycle event
        buf.send(
            TelemetryPayloadDTO(
                topic="telemetry.lifecycle",
                timestamp=datetime.now(UTC),
                payload_bytes=json.dumps(
                    {"event": "GameProcessStateChanged", "state": "RUNNING_ACTIVE", "pid": 9999}
                ).encode("utf-8"),
            )
        )

        # 4. BOTH active clients must receive the event (stale client must not steal it)
        assert got_event["c1"].wait(timeout=3.0), "Client 1 did not receive broadcast SSE event"
        assert got_event["c2"].wait(timeout=3.0), "Client 2 did not receive broadcast SSE event"
        t1.join(timeout=2.0)
        t2.join(timeout=2.0)

        for name in ("c1", "c2"):
            assert len(received[name]) == 1
            assert received[name][0]["topic"] == "telemetry.lifecycle"
            inner = json.loads(str(received[name][0]["payload"]))
            assert inner["state"] == "RUNNING_ACTIVE"
            assert inner["pid"] == 9999
    finally:
        server.stop()


def test_stream_use_case_emits_keepalive_on_idle() -> None:
    """GetTelemetryStreamUseCase emits telemetry.keepalive frames after keepalive_interval elapses."""
    buf = BufferedQueueAdapter(maxsize=10)
    stream_uc = GetTelemetryStreamUseCase(queue=buf)

    gen = stream_uc.stream_events(timeout=0.02, keepalive_interval=0.05)
    try:
        frame = next(gen)
        assert frame.topic == "telemetry.keepalive"
        assert frame.payload_bytes == b""
    finally:
        gen.close()
