---
title: "RFC 0001: Host-Side `GameProcessMonitor` & Cross-Fleet Game Lifecycle Contract"
tags: ["rfc", "architecture", "ed-telemetry", "game-process", "lifecycle", "control-plane", "hexagonal"]
created_at: "2026-12-16"
last_updated_at: "2026-12-16"
---

# RFC 0001: Host-Side `GameProcessMonitor` & Cross-Fleet Game Lifecycle Contract

## 1. Plain-Language Summary

*Elite Dangerous* writes a `Shutdown` Journal event when a player exits cleanly, and rewrites `Status.json` only when a ship/player flag changes. If the game **crashes** or is **force-killed** (`Alt+F4` / Task Manager), no `Shutdown` event is ever written; meanwhile, a player sitting AFK in a hangar produces zero `Status.json` updates for 30+ minutes even though the game is still running.

Because `ed-telemetry` runs directly on the gaming host, it can observe the OS process table for `EliteDangerous64.exe` and combine that with Journal/Status activity to report **100% accurate game lifecycle state** (`RUNNING_ACTIVE`, `RUNNING_IDLE`, `STOPPED_CLEAN`, `STOPPED_CRASH_OR_KILL`) to downstream fleet clients (`ed-event-client`, `ed-state-client`, UI dashboards).

---

## 2. Hexagonal Architecture (`ed-telemetry`)

`GameProcessMonitor` runs as a lightweight `asyncio` background task inside `ed-telemetry`'s server lifespan (not a separate OS daemon), strictly following Hexagonal Architecture:

```mermaid
flowchart LR
    subgraph OS["Host OS Environment (Decoupled)"]
        WIN["WindowsProcessProbeAdapter\n(Win32 / psutil)"]
        LIN["LinuxProcfsProbeAdapter\n(/proc/<pid>/cmdline for Proton/Wine)"]
        FAKE["FakeProcessProbeAdapter\n(Unit Tests)"]
    end

    subgraph CORE["ed-telemetry Core"]
        PORT["Driven Port:\nProcessProbePort"]
        MON["GameProcessMonitor\n(State Machine + 3-5s Poll)"]
        GPORT["Driving Port:\nGameProcessStatusPort"]
    end

    subgraph API["Driving Adapters (API Server)"]
        REST["GET /api/v1/system/game-process\n(plane=system, Authenticated)"]
        HB["GET /api/v1/state/heartbeat\n(Optional summary field)"]
        SSE["GET /api/v1/stream\n(topic=telemetry.lifecycle)"]
    end

    WIN --> PORT
    LIN --> PORT
    FAKE --> PORT
    PORT --> MON
    MON --> GPORT
    GPORT --> REST
    GPORT --> HB
    MON --> SSE
```

### 2.1 Driven Port & OS Decoupling (`ProcessProbePort`)
- **Port (`core/ports/driven/process_probe_port.py`):**
  - `find_process(target_names: tuple[str, ...]) -> ProcessMatch | None` returning an immutable `ProcessMatch(pid: int, name: str, started_at_utc: str | None)` or `None`.
- **Why Windows and Linux differ (Critical Proton/Wine Detail):**
  - **Windows:** `EliteDangerous64.exe` appears directly as the executable image name (case-insensitive).
  - **Linux (Steam / Proton / Wine):** Linux truncates `/proc/<pid>/comm` to **15 characters** (`EliteDangerous6`), so matching `comm` alone fails! A Linux adapter **must** inspect `/proc/<pid>/cmdline` (null-separated command line) for `EliteDangerous64.exe` (case-insensitive).
  - **Adapter Strategy:** Select the concrete adapter at the composition root (`bootstrap/container.py`) based on `sys.platform` (`win32` -> `WindowsProcessProbeAdapter`, `linux` -> `LinuxProcfsProbeAdapter`), or use a single `PsutilProcessProbeAdapter` that inspects both `proc.info["name"]` and `proc.info["cmdline"]` across Windows and Linux with zero OS branching in `core/`.

### 2.2 State Machine (`GameProcessMonitor`)
Polls `ProcessProbePort` every `3–5` seconds (configurable, ~0% CPU) and combines process presence with `last_telemetry_at_utc` and `last_event_name`:

| `EliteDangerous64.exe` Alive? | Telemetry Signal | `process_state` | `exit_reason` |
| :---: | :--- | :--- | :--- |
| **Yes** | Telemetry written within `idle_threshold_sec` (default `300s`) | `RUNNING_ACTIVE` | `null` |
| **Yes** | No telemetry for `>= idle_threshold_sec` | `RUNNING_IDLE` | `null` |
| **No** | Preceded by Journal `Shutdown` event | `STOPPED_CLEAN` | `"clean_shutdown"` |
| **No** | PID vanished **without** preceding `Shutdown` | `STOPPED_CRASH_OR_KILL` | `"crash_or_force_kill"` |
| **No** *(startup)* | Never observed running since `ed-telemetry` started | `STOPPED` | `null` |

---

## 3. API & Wire Contract

### 3.1 Canonical REST Endpoint: `GET /api/v1/system/game-process`
- **Plane:** `system` | **Auth:** Required (never exposed on unauthenticated `/api/v1/health`).
- **Response (`200 OK`):**

```json
{
  "state": "RUNNING_ACTIVE",
  "is_running": true,
  "pid": 14820,
  "process_name": "EliteDangerous64.exe",
  "started_at_utc": "2026-12-16T22:10:00+00:00",
  "last_telemetry_at_utc": "2026-12-16T22:55:12+00:00",
  "exit_reason": null
}
```

### 3.2 Live Push SSE Event: `GET /api/v1/stream`
- **Topic:** `telemetry.lifecycle` | **Event Name:** `GameProcessStateChanged`
- **Emission Rule:** Emitted **only on state transitions** (`STOPPED -> RUNNING_ACTIVE`, `RUNNING_ACTIVE -> RUNNING_IDLE`, `RUNNING_ACTIVE -> STOPPED_CRASH_OR_KILL`, etc.) — zero periodic spam.

---

## 4. Cross-Fleet Impact Analysis (`ed-*` Ecosystem)

| Package | Affected? | Required Change & Rationale |
| :--- | :---: | :--- |
| **`ed-telemetry`** | **Yes (Producer)** | Add `ProcessProbePort`, OS adapters (`Windows`/`Linux`/`Fake`), `GameProcessMonitor` background task, `GET /api/v1/system/game-process`, and SSE `telemetry.lifecycle` transition emissions. |
| **`ed-client-core`** | **Yes (Control-Plane DTO & Hydrator)** | Add frozen `GameProcessEvent` in `ed_client_core.control` (exact same module as `StreamConnectedEvent`, `FileDeltaEvent`, and `TelemetryAuditEvent`) and hydrate `telemetry.lifecycle` / `GameProcessStateChanged` frames inside `hydrate_frame()`. |
| **`ed-event-client`** | **Yes (Re-Export & Routing)** | Re-export `GameProcessEvent` from `ed_client_core` and route it to `@client.on(GameProcessEvent)` without leaking into `@client.on(JournalEvent)`. |
| **`ed-state-client`** | **Yes (Consumer)** | Add a `SessionState` slice (`process_state`, `is_game_running`, `exit_reason`) and treat `STOPPED_CRASH_OR_KILL` / `STOPPED_CLEAN` identically to `Shutdown` (clearing transient `station_name`, `market_id`, `docked`, `combat_target`). |
| **`ed-integration-smoke`** | **Yes (Verification)** | Add smoke test verifying `GET /api/v1/system/game-process` and `GameProcessEvent` hydration. |
| **`ed-models`** | **No** | **Do NOT add to `ed-models`.** `ed-models` is strictly Frontier's *Elite Dangerous* game schema. |
| **`ed-schema`, `ed-transport`, `ed-ui-*`** | **No** | `ed-schema` is the endpoint/external schema contract engine (optional if registering REST endpoint contracts later); transport and UI layers require zero structural changes. |

### 4.1 Cross-Fleet Governance Requirement

Every affected repository (`ed-telemetry`, `ed-client-core`, `ed-event-client`, `ed-state-client`, and `ed-integration-smoke`) **must** author and approve its own repository-local **ADR** and **SDD** articulating the exact modules, ports, DTOs, tests, and behavioral changes required to support `GameProcessMonitor` before implementation begins in that repository.
