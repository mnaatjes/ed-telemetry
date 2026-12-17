---
title: "ADR 0047: Host-Side `GameProcessMonitor`, Zero-Dependency OS Probes & `/api/v1/system/game-process`"
status: "Accepted"
tags: ["adr", "architecture", "ed-telemetry", "game-process", "hexagonal", "zero-dependency", "rfc-0001"]
created_at: "2026-12-17"
last_updated_at: "2026-12-17"
traceability:
  rfcs:
    - "../rfcs/0001_game_process_monitor_and_cross_fleet_lifecycle_contract.md"
  sdds:
    - "../designs/0039_game_process_monitor_implementation_design.md"
---

# ADR 0047: Host-Side `GameProcessMonitor`, Zero-Dependency OS Probes & `/api/v1/system/game-process`

## 1. Context & Problem Statement

Per [RFC 0001](../rfcs/0001_game_process_monitor_and_cross_fleet_lifecycle_contract.md), *Elite Dangerous* does not emit a `Shutdown` Journal event on crashes or force-kills (`Alt+F4`), and `Status.json` is change-driven rather than periodic (remaining silent during AFK hangar sessions).

`ed-telemetry` is a **zero-external-dependency** (`dependencies = []`), threaded (`threading.Thread` + `ThreadingHTTPServer`) hexagonal daemon running directly on the gaming host (Windows or Linux/Proton). We must add host-side `EliteDangerous64.exe` process monitoring **without** introducing third-party runtime dependencies (such as `psutil`), without spawning noisy subprocesses, and without leaking OS-specific code into `core/`.

---

## 2. Architectural Decisions

### 2.1 Zero-Dependency Stdlib OS Adapters Behind `ProcessProbePort`
- Define a pure driven port `ProcessProbePort(DrivenPort, Protocol)` in `core/ports/driven/process_probe_port.py` with `find_process(target_names: tuple[str, ...]) -> ProcessMatch | None`.
- Implement two **100% Python stdlib** driven adapters under `adapters/driven/process/`:
  1. **`LinuxProcfsProbeAdapter`:** Scans `/proc/<pid>/cmdline` (null-separated) for case-insensitive matches against `target_names` (handling Steam/Proton/Wine where `/proc/<pid>/comm` is truncated to 15 chars as `EliteDangerous6`), reading `st_ctime` for approximate start time. Zero subprocesses.
  2. **`WindowsProcessProbeAdapter`:** Uses stdlib `ctypes` (`kernel32.CreateToolhelp32Snapshot`, `Process32FirstW`, `Process32NextW`) to enumerate running process image names with zero subprocesses and zero console-window flash.
- Composition root (`bootstrap/container.py`) selects the concrete adapter via `sys.platform` (`win32` vs. `linux`), keeping `core/` 100% OS-agnostic.
- Provide `FakeProcessProbeAdapter` in `tests/doubles/fake_process_probe.py` for deterministic unit tests (`HEXA-TRUTH-27`).

### 2.2 Threaded `GameProcessMonitor` & Pure State Machine
- Encapsulate the transition rules in a pure domain model (`core/domain/game_process.py`: `GameProcessState`, `GameProcessSnapshot`, `evaluate_process_transition(...)`) with zero threading or OS imports.
- Run a daemon `threading.Thread` (`adapters/driven/process/monitor.py`) waking every `poll_interval_sec` (default `3.0s`, interruptible via `threading.Event`) that:
  1. Queries `ProcessProbePort.find_process(("EliteDangerous64.exe",))`.
  2. Reads latest telemetry timestamp + last event name from the existing telemetry state/buffer.
  3. Evaluates `evaluate_process_transition(...)` (`STOPPED`, `RUNNING_ACTIVE`, `RUNNING_IDLE`, `STOPPED_CLEAN`, `STOPPED_CRASH_OR_KILL`).
  4. On **state transition only**, publishes a `TelemetryEvent(topic="telemetry.lifecycle", event_name="GameProcessStateChanged", ...)` to the existing SSE egress bus (`TelemetryEgressPort`).

### 2.3 Authenticated System Plane Endpoint (`GET /api/v1/system/game-process`)
- Expose `GET /api/v1/system/game-process` in `adapters/driving/api/server.py` (`plane="system"`, **authenticated** — never exposed on unauthenticated `/api/v1/health`) backed by driving port `GetGameProcessStatusPort(DrivingPort, Protocol)` and stateless `GetGameProcessStatusUseCase`.
- Emit transition-only SSE events on existing `/api/v1/stream` (`topic="telemetry.lifecycle"`, `event="GameProcessStateChanged"`).

---

## 3. Consequences

### Positive
- Preserves `ed-telemetry`'s `dependencies = []` zero-dependency guarantee and standalone bundle simplicity.
- Detects crashes, force-kills, and AFK idle sessions with ~0% CPU and zero subprocess overhead on both Windows and Linux/Proton.
- Satisfies all hexagonal boundary rules (`import-linter`, stateless use cases, test double parity).

### Trade-Offs
- Maintaining two small (~60-line) stdlib OS adapters (`ctypes` Win32 + `/proc` scan) instead of `psutil`; mitigated by isolating both strictly behind `ProcessProbePort` and testing the state machine 100% via `FakeProcessProbeAdapter`.

---

## 4. Related Documents

- [RFC 0001: Host-Side `GameProcessMonitor` & Cross-Fleet Game Lifecycle Contract](../rfcs/0001_game_process_monitor_and_cross_fleet_lifecycle_contract.md)
- [SDD 0039: `GameProcessMonitor` Implementation Design](../designs/0039_game_process_monitor_implementation_design.md)
