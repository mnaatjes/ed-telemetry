#!/usr/bin/env python3
"""Zero-dependency live host verification harness for ed-telemetry GameProcessMonitor (SDD 0040)."""

from __future__ import annotations

import argparse
import json
import os
import queue
import sys
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

REQUIRED_JSON_FIELDS = frozenset(
    {
        "state",
        "is_running",
        "pid",
        "process_name",
        "started_at_utc",
        "last_telemetry_at_utc",
        "exit_reason",
    }
)

VALID_STATES = frozenset(
    {
        "STOPPED",
        "RUNNING_ACTIVE",
        "RUNNING_IDLE",
        "STOPPED_CLEAN",
        "STOPPED_CRASH_OR_KILL",
    }
)


@dataclass(frozen=True)
class StageResult:
    """Outcome of a single host verification stage."""

    stage: str
    passed: bool
    detail: str


class _SseLifecycleWatcher:
    """Background SSE consumer capturing telemetry.lifecycle events from /api/v1/events/stream."""

    def __init__(self, base_url: str, api_key: str | None) -> None:
        self._url = f"{base_url.rstrip('/')}/api/v1/events/stream"
        self._api_key = api_key
        self._stop_event = threading.Event()
        self.connected_event = threading.Event()
        self.events: queue.Queue[dict[str, Any]] = queue.Queue()
        self.error: str | None = None
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        """Start the background SSE reader thread."""
        self._thread = threading.Thread(target=self._run, name="sse-lifecycle-verifier", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        """Signal the SSE reader thread to stop."""
        self._stop_event.set()

    def drain_events(self) -> list[dict[str, Any]]:
        """Drain and return all buffered telemetry.lifecycle event payloads."""
        drained: list[dict[str, Any]] = []
        while True:
            try:
                drained.append(self.events.get_nowait())
            except queue.Empty:
                return drained

    def wait_for_state(self, expected_state: str, timeout: float) -> dict[str, Any] | None:
        """Wait up to timeout seconds for a GameProcessStateChanged payload matching expected_state."""
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self.error is not None:
                return None
            remaining = max(0.05, deadline - time.monotonic())
            try:
                payload = self.events.get(timeout=min(0.5, remaining))
            except queue.Empty:
                continue
            if payload.get("event") == "GameProcessStateChanged" and payload.get("state") == expected_state:
                return payload
        return None

    def _run(self) -> None:
        headers: dict[str, str] = {"Accept": "text/event-stream"}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"
        req = urllib.request.Request(self._url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=None) as resp:
                for raw_line in resp:
                    if self._stop_event.is_set():
                        return
                    line = raw_line.decode("utf-8", errors="replace").strip()
                    if not line.startswith("data: "):
                        continue
                    try:
                        envelope = json.loads(line[6:])
                    except json.JSONDecodeError:
                        continue
                    if envelope.get("event") == "connected":
                        self.connected_event.set()
                        continue
                    if envelope.get("topic") == "telemetry.lifecycle":
                        raw_payload = envelope.get("payload", "")
                        try:
                            inner = json.loads(raw_payload) if isinstance(raw_payload, str) else raw_payload
                        except json.JSONDecodeError:
                            continue
                        if isinstance(inner, dict):
                            self.events.put(inner)
        except Exception as err:
            if not self._stop_event.is_set():
                self.error = str(err)


def _fetch_game_process(base_url: str, api_key: str | None) -> tuple[int, dict[str, str], dict[str, Any] | None]:
    """Call GET /api/v1/system/game-process and return (status_code, headers_lower, parsed_json)."""
    url = f"{base_url.rstrip('/')}/api/v1/system/game-process"
    headers: dict[str, str] = {}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=5.0) as resp:
            hdrs = {k.lower(): v for k, v in resp.headers.items()}
            body = json.loads(resp.read().decode("utf-8"))
            return resp.status, hdrs, body
    except urllib.error.HTTPError as err:
        hdrs = {k.lower(): v for k, v in err.headers.items()} if err.headers else {}
        return err.code, hdrs, None


def _wait_for_rest_state(
    base_url: str,
    api_key: str | None,
    expected_state: str,
    timeout: float,
) -> dict[str, Any] | None:
    """Poll GET /api/v1/system/game-process until state matches expected_state or timeout expires."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        status, _, body = _fetch_game_process(base_url, api_key)
        if status == 200 and body is not None and body.get("state") == expected_state:
            return body
        time.sleep(1.0)
    return None


def _run_stage_1(
    base_url: str,
    api_key: str | None,
    sse: _SseLifecycleWatcher,
    allow_unauthenticated: bool,
) -> StageResult:
    """Stage 1: Verify auth enforcement, REST schema/headers, and SSE connected handshake."""
    if not allow_unauthenticated:
        unauth_status, _, _ = _fetch_game_process(base_url, api_key=None)
        if unauth_status != 401:
            return StageResult(
                stage="Stage 1: Auth & Cold Start",
                passed=False,
                detail=f"Expected 401 without API key, got HTTP {unauth_status}",
            )

    status, headers, body = _fetch_game_process(base_url, api_key=api_key)
    if status != 200 or body is None:
        return StageResult(
            stage="Stage 1: Auth & Cold Start",
            passed=False,
            detail=f"Expected HTTP 200 JSON from /api/v1/system/game-process, got HTTP {status}",
        )

    missing_fields = REQUIRED_JSON_FIELDS - set(body.keys())
    if missing_fields:
        return StageResult(
            stage="Stage 1: Auth & Cold Start",
            passed=False,
            detail=f"Response missing required fields: {sorted(missing_fields)}",
        )

    if body.get("state") not in VALID_STATES:
        return StageResult(
            stage="Stage 1: Auth & Cold Start",
            passed=False,
            detail=f"Invalid state value: {body.get('state')!r}",
        )

    src = headers.get("x-telemetry-source")
    plane = headers.get("x-telemetry-plane")
    if src != "process-monitor" or plane != "system":
        return StageResult(
            stage="Stage 1: Auth & Cold Start",
            passed=False,
            detail=f"Unexpected headers X-Telemetry-Source={src!r}, X-Telemetry-Plane={plane!r}",
        )

    if not sse.connected_event.wait(timeout=5.0):
        return StageResult(
            stage="Stage 1: Auth & Cold Start",
            passed=False,
            detail=f"SSE stream did not emit connected handshake (error={sse.error})",
        )

    return StageResult(
        stage="Stage 1: Auth & Cold Start",
        passed=True,
        detail=(
            f"HTTP 200 OK, headers valid, SSE connected, "
            f"current state={body['state']} (is_running={body['is_running']})"
        ),
    )


def _run_interactive_stages(
    base_url: str,
    api_key: str | None,
    sse: _SseLifecycleWatcher,
    timeout: float,
    skip_crash_test: bool,
) -> list[StageResult]:
    """Run Stages 2-5 interactively against the live host."""
    results: list[StageResult] = []

    # Stage 2: Launch detection
    sse.drain_events()
    print("\n[Stage 2] Ensure Elite Dangerous is STOPPED, then launch Elite Dangerous now.")
    print(f"          Waiting up to {int(timeout)}s for STOPPED -> RUNNING_ACTIVE...")
    sse_launch = sse.wait_for_state("RUNNING_ACTIVE", timeout=timeout)
    rest_launch = _wait_for_rest_state(base_url, api_key, "RUNNING_ACTIVE", timeout=10.0)
    if sse_launch is not None and rest_launch is not None and rest_launch.get("is_running") is True:
        pid = rest_launch.get("pid")
        results.append(
            StageResult(
                stage="Stage 2: Launch Detection",
                passed=True,
                detail=f"Detected RUNNING_ACTIVE on REST + SSE (pid={pid}, process={rest_launch.get('process_name')})",
            )
        )
    else:
        results.append(
            StageResult(
                stage="Stage 2: Launch Detection",
                passed=False,
                detail=f"Launch transition incomplete (sse_seen={sse_launch is not None}, rest_state={rest_launch})",
            )
        )
        return results

    # Stage 3: Steady-state silence (12s = 4 poll cycles)
    sse.drain_events()
    print("\n[Stage 3] Leave Elite Dangerous running for 12s to verify zero duplicate SSE events...")
    time.sleep(12.0)
    spurious = sse.drain_events()
    if len(spurious) == 0:
        results.append(
            StageResult(
                stage="Stage 3: Steady-State Silence",
                passed=True,
                detail="0 duplicate telemetry.lifecycle events over 12s (4 poll cycles)",
            )
        )
    else:
        results.append(
            StageResult(
                stage="Stage 3: Steady-State Silence",
                passed=False,
                detail=f"Received {len(spurious)} unexpected steady-state SSE lifecycle events",
            )
        )

    # Stage 4: Clean shutdown
    sse.drain_events()
    print("\n[Stage 4] Exit Elite Dangerous normally via 'Exit to Desktop' (writes Shutdown journal event).")
    print(f"          Waiting up to {int(timeout)}s for RUNNING_ACTIVE -> STOPPED_CLEAN...")
    sse_clean = sse.wait_for_state("STOPPED_CLEAN", timeout=timeout)
    rest_clean = _wait_for_rest_state(base_url, api_key, "STOPPED_CLEAN", timeout=10.0)
    if (
        sse_clean is not None
        and rest_clean is not None
        and rest_clean.get("exit_reason") == "clean_shutdown"
        and rest_clean.get("is_running") is False
    ):
        results.append(
            StageResult(
                stage="Stage 4: Clean Shutdown",
                passed=True,
                detail="Detected STOPPED_CLEAN (exit_reason='clean_shutdown') on REST + SSE",
            )
        )
    else:
        results.append(
            StageResult(
                stage="Stage 4: Clean Shutdown",
                passed=False,
                detail=f"Clean shutdown mismatch (sse={sse_clean}, rest={rest_clean})",
            )
        )

    if skip_crash_test:
        return results

    # Stage 5: Crash / Force-Kill
    sse.drain_events()
    print("\n[Stage 5] Relaunch Elite Dangerous, wait for detection, then force-kill it (kill -9 / End Task).")
    print(f"          Waiting up to {int(timeout)}s for RUNNING_ACTIVE...")
    if sse.wait_for_state("RUNNING_ACTIVE", timeout=timeout) is None:
        results.append(
            StageResult(
                stage="Stage 5: Crash / Force-Kill",
                passed=False,
                detail="Timed out waiting for relaunch RUNNING_ACTIVE before force-kill",
            )
        )
        return results

    _, _, running_body = _fetch_game_process(base_url, api_key)
    running_pid = running_body.get("pid") if running_body else None
    print(f"          Game detected (pid={running_pid}). Force-kill the process now!")
    sse.drain_events()
    sse_crash = sse.wait_for_state("STOPPED_CRASH_OR_KILL", timeout=timeout)
    rest_crash = _wait_for_rest_state(base_url, api_key, "STOPPED_CRASH_OR_KILL", timeout=10.0)
    if (
        sse_crash is not None
        and rest_crash is not None
        and rest_crash.get("exit_reason") == "crash_or_force_kill"
        and rest_crash.get("is_running") is False
    ):
        results.append(
            StageResult(
                stage="Stage 5: Crash / Force-Kill",
                passed=True,
                detail="Detected STOPPED_CRASH_OR_KILL (exit_reason='crash_or_force_kill') on REST + SSE",
            )
        )
    else:
        results.append(
            StageResult(
                stage="Stage 5: Crash / Force-Kill",
                passed=False,
                detail=f"Crash/force-kill mismatch (sse={sse_crash}, rest={rest_crash})",
            )
        )

    return results


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for live host GameProcessMonitor verification."""
    parser = argparse.ArgumentParser(
        description="Verify ed-telemetry GameProcessMonitor REST + SSE behavior on a live host (SDD 0040)."
    )
    parser.add_argument("--url", default="http://127.0.0.1:8080", help="Base URL of ed-telemetry daemon.")
    parser.add_argument("--api-key", default=os.environ.get("ED_API_KEY"), help="API key (default: $ED_API_KEY).")
    parser.add_argument(
        "--mode",
        choices=("quick", "interactive"),
        default="interactive",
        help="quick = Stage 1 smoke check only; interactive = full 5-stage live gameplay matrix.",
    )
    parser.add_argument("--timeout", type=float, default=120.0, help="Per-stage transition wait timeout in seconds.")
    parser.add_argument(
        "--allow-unauthenticated",
        action="store_true",
        help="Skip the Stage 1 HTTP 401 unauthenticated check (only for daemons started without an API key).",
    )
    parser.add_argument(
        "--skip-crash-test",
        action="store_true",
        help="Skip Stage 5 (force-kill/crash test) in interactive mode.",
    )
    args = parser.parse_args(argv)

    if not args.api_key and not args.allow_unauthenticated:
        print("ERROR: Provide --api-key or set ED_API_KEY (or pass --allow-unauthenticated).", file=sys.stderr)
        return 2

    sse = _SseLifecycleWatcher(base_url=args.url, api_key=args.api_key)
    sse.start()
    try:
        try:
            stage1 = _run_stage_1(
                base_url=args.url,
                api_key=args.api_key,
                sse=sse,
                allow_unauthenticated=args.allow_unauthenticated,
            )
        except urllib.error.URLError as err:
            print(f"ERROR: Could not reach {args.url}: {err}", file=sys.stderr)
            return 2

        results = [stage1]
        if stage1.passed and args.mode == "interactive":
            results.extend(
                _run_interactive_stages(
                    base_url=args.url,
                    api_key=args.api_key,
                    sse=sse,
                    timeout=args.timeout,
                    skip_crash_test=args.skip_crash_test,
                )
            )
    finally:
        sse.stop()

    print("\n=== GameProcessMonitor Host Verification Report ===")
    all_passed = True
    for result in results:
        status_tag = "PASS" if result.passed else "FAIL"
        print(f"[{status_tag}] {result.stage}: {result.detail}")
        if not result.passed:
            all_passed = False

    return 0 if all_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
