---
title: "SDD 0040: `GameProcessMonitor` Host Acceptance & Live Verification Design"
tags: ["sdd", "architecture", "ed-telemetry", "game-process", "verification", "testing"]
created_at: "2026-12-17"
last_updated_at: "2026-12-17"
traceability:
  rfcs:
    - "../rfcs/0001_game_process_monitor_and_cross_fleet_lifecycle_contract.md"
  adrs:
    - "../adr/0047_game_process_monitor_and_lifecycle_endpoint.md"
  designs:
    - "./0039_game_process_monitor_implementation_design.md"
---

# SDD 0040: `GameProcessMonitor` Host Acceptance & Live Verification Design

## 1. Purpose & Scope

Unit tests in `tests/unit/test_linux_procfs_probe.py` and `tests/unit/test_game_process_monitor.py` validate `GameProcessMonitor` against simulated `/proc` fixtures and in-memory test doubles. Before propagating `GameProcessEvent` contracts into downstream fleet packages (`ed-client-core`, `ed-event-client`, `ed-state-client`), the live daemon MUST be verified on a real gameplay host (`michael-desktop`) running the actual OS kernel and Steam/Proton or native Windows process table.

This Software Design Document specifies:

1. The **5-stage Host Acceptance Matrix** covering authentication, launch detection, steady-state silence, clean shutdown, and crash/force-kill detection.
2. The **Zero-Dependency Interactive Verification Harness** (`scripts/verify_game_process_host.py`) that validates both REST (`GET /api/v1/system/game-process`) and SSE (`GET /api/v1/events/stream`, topic `telemetry.lifecycle`) concurrently.
3. Explicit **Pass/Fail Invariants** and exit codes so host verification is repeatable across releases.

---

## 2. Verification Architecture

```mermaid
flowchart LR
    V["verify_game_process_host.py"] -->|"GET /api/v1/system/game-process"| REST["ed-telemetry HTTP Server"]
    V -->|"Background SSE Thread: GET /api/v1/events/stream"| SSE["ed-telemetry SSE Stream"]
    REST --> MON["GameProcessMonitorThread"]
    SSE --> MON
    MON -->|"3s poll"| OS["Host OS Process Table (/proc or Win32 Toolhelp32)"]
    MON -->|"Latest journal event"| DB["SQLite Journal Store (Shutdown detection)"]
```

### 2.1 Dual-Channel Verification Principle

A passing host test MUST confirm synchronization across **both** channels simultaneously:

- **Pull Channel (REST):** `GET /api/v1/system/game-process` returns `200 OK`, headers `X-Telemetry-Source: process-monitor` and `X-Telemetry-Plane: system`, and accurate JSON state.
- **Push Channel (SSE):** `GET /api/v1/events/stream` emits a `telemetry.lifecycle` frame whose inner JSON payload has `"event": "GameProcessStateChanged"` **only** when `state` changes, with zero duplicate frames during steady-state polling.

---

## 3. Five-Stage Host Acceptance Matrix

| Stage | Name | Operator Action | Expected REST State | Expected SSE Behavior | Pass Invariant |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Stage 1** | Auth & Cold Start | Ensure Elite Dangerous is **not** running | Unauthenticated -> `401`; Authenticated -> `200`, `state == "STOPPED"` (or prior terminal state), `is_running == false`, `pid == null` | Stream connects (`{"event":"connected"}`) | `INV-HOST-01`: Auth enforced; `is_running is False` |
| **Stage 2** | Launch Detection | Launch Elite Dangerous (`EliteDangerous64.exe`) | Within `<= 10s`: `state == "RUNNING_ACTIVE"`, `is_running == true`, `pid > 0`, `process_name == "EliteDangerous64.exe"`, `exit_reason == null` | Exactly 1 `telemetry.lifecycle` event with `state == "RUNNING_ACTIVE"` | `INV-HOST-02`: OS probe detects real game PID; SSE fires once |
| **Stage 3** | Steady-State Silence | Keep game running for `12s` (`4` poll cycles at `3s`) | `is_running == true`, same `pid` | **0** additional `telemetry.lifecycle` events | `INV-HOST-03`: Transition-only emission; zero steady-state spam |
| **Stage 4** | Clean Shutdown | Exit game normally via **Exit to Desktop** (writes `Shutdown` journal event) | Within `<= 10s`: `state == "STOPPED_CLEAN"`, `is_running == false`, `pid == null`, `exit_reason == "clean_shutdown"` | Exactly 1 `telemetry.lifecycle` event with `state == "STOPPED_CLEAN"` and `exit_reason == "clean_shutdown"` | `INV-HOST-04`: Journal `Shutdown` correlation classifies clean exit |
| **Stage 5** | Crash / Force-Kill | Relaunch game (`RUNNING_ACTIVE`), then terminate abruptly (`kill -9 <pid>` on Linux or End Task on Windows) | Within `<= 10s`: `state == "STOPPED_CRASH_OR_KILL"`, `is_running == false`, `pid == null`, `exit_reason == "crash_or_force_kill"` | Exactly 1 `telemetry.lifecycle` event with `state == "STOPPED_CRASH_OR_KILL"` and `exit_reason == "crash_or_force_kill"` | `INV-HOST-05`: Absent `Shutdown` event classifies abrupt termination |

---

## 4. Verification Harness Specification (`scripts/verify_game_process_host.py`)

### 4.1 Runtime Constraints

- **Zero External Dependencies:** Must use Python standard library only (`argparse`, `json`, `os`, `queue`, `sys`, `threading`, `time`, `urllib.request`, `urllib.error`) so it runs directly inside any `ed-telemetry` host environment without extra installs.
- **Credential Resolution:** Accepts `--api-key`, falls back to `$ED_API_KEY`, or runs unauthenticated check only when `--allow-unauthenticated` is explicitly passed.

### 4.2 Operating Modes

1. **Quick Smoke Mode (`--mode quick`):**
   - Runs **Stage 1** only (unauthenticated `401` check + authenticated `GET /api/v1/system/game-process` schema & header check + SSE `connected` handshake).
   - Non-interactive; completes in `< 3 seconds`; suitable for post-upgrade health verification on `michael-desktop`.
2. **Full Interactive Mode (`--mode interactive`, default):**
   - Spawns a background daemon thread consuming `GET /api/v1/events/stream` and pushing every `telemetry.lifecycle` payload into a thread-safe `queue.Queue`.
   - Walks the operator through Stages 1 -> 2 -> 3 -> 4 -> 5 with explicit prompts and configurable transition timeout (`--timeout`, default `120s`).
   - Allows skipping Stage 4 or Stage 5 if the operator only wants to verify launch/shutdown (`--skip-crash-test`).

### 4.3 Exit Codes

| Exit Code | Meaning |
| :--- | :--- |
| `0` | All executed stages passed every invariant. |
| `1` | One or more stage assertions failed (HTTP status, headers, JSON schema, or missing/duplicate SSE transition). |
| `2` | Connection error or missing API key configuration. |

---

## 5. Promotion Gate to Downstream Fleet Packages

Work on downstream packages (`ed-client-core`, `ed-event-client`, `ed-state-client`, `ed-integration-smoke`) per RFC 0001 §4.1 begins only after:

1. `ed-telemetry` PR #120 is merged and released (`v1.2.0`).
2. `michael-desktop` is upgraded to `ed-telemetry==1.2.0`.
3. `scripts/verify_game_process_host.py --mode interactive` exits `0` across Stages 1–5 on `michael-desktop`.
