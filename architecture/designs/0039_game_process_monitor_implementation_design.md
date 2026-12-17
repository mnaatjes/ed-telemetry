---
title: "SDD 0039: `GameProcessMonitor` Implementation Design (`ed-telemetry`)"
tags: ["sdd", "architecture", "ed-telemetry", "game-process", "hexagonal", "windows", "linux"]
created_at: "2026-12-17"
last_updated_at: "2026-12-17"
traceability:
  rfcs:
    - "../rfcs/0001_game_process_monitor_and_cross_fleet_lifecycle_contract.md"
  adrs:
    - "../adr/0047_game_process_monitor_and_lifecycle_endpoint.md"
---

# SDD 0039: `GameProcessMonitor` Implementation Design (`ed-telemetry`)

## 1. Executive Summary

This Software Design Document (SDD) specifies the exact domain models, hexagonal ports, zero-dependency Windows & Linux process probe adapters, threaded monitor service, REST endpoint (`GET /api/v1/system/game-process`), SSE `telemetry.lifecycle` emission, composition root wiring, and test suite for `ed-telemetry`.

---

## 2. Module Topology (`src/ed_telemetry/`)

```text
src/ed_telemetry/
├── core/
│   ├── domain/
│   │   └── game_process.py                  # GameProcessState(StrEnum), ProcessMatch, GameProcessSnapshot, evaluate_process_transition()
│   ├── ports/
│   │   ├── driven/
│   │   │   └── process_probe_port.py        # ProcessProbePort(DrivenPort, Protocol) & GameProcessStorePort(DrivenPort, Protocol)
│   │   ├── driving/
│   │   │   └── game_process_port.py         # GetGameProcessStatusPort(DrivingPort, Protocol)
│   │   └── dto/
│   │       └── telemetry_dto.py             # Add GameProcessStatusDTO
│   └── use_cases/
│       └── get_game_process_status.py       # Stateless GetGameProcessStatusUseCase(GetGameProcessStatusPort)
├── adapters/
│   ├── driven/
│   │   └── process/
│   │       ├── __init__.py
│   │       ├── linux_procfs.py              # LinuxProcfsProbeAdapter (stdlib /proc/<pid>/cmdline scan)
│   │       ├── windows_toolhelp.py          # WindowsProcessProbeAdapter (stdlib ctypes kernel32)
│   │       └── monitor.py                   # GameProcessMonitorThread (3s poll, transition-only SSE publish, thread-safe snapshot)
│   └── driving/
│       └── api/
│           └── server.py                    # Add authenticated GET /api/v1/system/game-process (plane="system")
└── bootstrap/
    └── container.py                         # Platform-switched ProcessProbePort + monitor lifecycle start/stop
```

---

## 3. Component Specifications

### 3.1 Pure Domain State Machine (`core/domain/game_process.py`)
- **`GameProcessState(StrEnum)`:** `STOPPED`, `RUNNING_ACTIVE`, `RUNNING_IDLE`, `STOPPED_CLEAN`, `STOPPED_CRASH_OR_KILL`.
- **`ProcessMatch` (`@dataclass(frozen=True)`):** `pid: int`, `process_name: str`, `started_at_utc: str | None`.
- **`GameProcessSnapshot` (`@dataclass(frozen=True)`):** `state: GameProcessState`, `is_running: bool`, `pid: int | None`, `process_name: str | None`, `started_at_utc: str | None`, `last_telemetry_at_utc: str | None`, `exit_reason: str | None`.
- **`evaluate_process_transition(prev: GameProcessSnapshot, match: ProcessMatch | None, *, now_utc: datetime, last_telemetry_utc: datetime | None, shutdown_seen: bool, idle_threshold_sec: float = 300.0) -> GameProcessSnapshot`:**
  1. If `match is not None`:
     - If `last_telemetry_utc is not None` and `(now_utc - last_telemetry_utc).total_seconds() >= idle_threshold_sec` -> `RUNNING_IDLE`.
     - Else -> `RUNNING_ACTIVE`.
  2. If `match is None`:
     - If `prev.is_running`:
       - If `shutdown_seen` -> `STOPPED_CLEAN` (`exit_reason="clean_shutdown"`).
       - Else -> `STOPPED_CRASH_OR_KILL` (`exit_reason="crash_or_force_kill"`).
     - Else -> preserve `prev.state` (`STOPPED`, `STOPPED_CLEAN`, or `STOPPED_CRASH_OR_KILL`).

### 3.2 Stdlib OS Adapters (`adapters/driven/process/`)
- **`LinuxProcfsProbeAdapter` (`linux_procfs.py`):**
  - Iterates numeric directories under `/proc` (configurable `proc_root: Path = Path("/proc")` for unit testing!).
  - Reads `cmdline` bytes, splits on `b"\x00"`, checks if any token ends with a lowercased target name (e.g., `elitedangerous64.exe`).
  - Ignores `FileNotFoundError` / `PermissionError` (short-lived processes).
- **`WindowsProcessProbeAdapter` (`windows_toolhelp.py`):**
  - Calls `ctypes.windll.kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)` and iterates `PROCESSENTRY32W` via `Process32FirstW` / `Process32NextW`, closing the handle in `finally:`.
  - Matches `szExeFile.lower()` against lowercased `target_names`.

### 3.3 Threaded Monitor & SSE Emission (`adapters/driven/process/monitor.py`)
- Holds a `threading.Lock`-protected `GameProcessSnapshot` (also implementing `GameProcessStorePort.get_snapshot()`).
- Daemon thread loops `while not stop_event.wait(poll_interval_sec):`, invoking `probe.find_process(...)` and `evaluate_process_transition(...)`.
- Whenever `new_snapshot.state != prev_snapshot.state`, publishes a `TelemetryEvent` (`topic="telemetry.lifecycle"`, `event_name="GameProcessStateChanged"`, JSON payload matching `asdict(new_snapshot)`) to the configured egress bus.

### 3.4 REST Endpoint (`adapters/driving/api/server.py`)
- Route: `GET /api/v1/system/game-process` (after `_authenticate_request()`).
- Returns `200 OK` JSON with `source="process-monitor"`, `plane="system"`, or `503 Service Unavailable` if `game_process_status_port` is unconfigured.

---

## 4. Verification Plan

1. **Pure State Machine Tests (`tests/unit/test_game_process_domain.py`):**
   - `STOPPED -> RUNNING_ACTIVE -> RUNNING_IDLE -> RUNNING_ACTIVE`
   - `RUNNING_ACTIVE -> STOPPED_CLEAN` (with `shutdown_seen=True`)
   - `RUNNING_ACTIVE -> STOPPED_CRASH_OR_KILL` (with `shutdown_seen=False`)
2. **Linux Procfs Adapter Tests (`tests/unit/test_linux_procfs_probe.py`):**
   - Uses `tmp_path` fake `/proc/<pid>/cmdline` containing Proton command line (`Z:\...\EliteDangerous64.exe`) and verifies match + graceful skip of unreadable/vanished PIDs.
3. **Monitor & Endpoint Integration Tests (`tests/unit/test_game_process_monitor.py`):**
   - Uses `FakeProcessProbeAdapter` (`tests/doubles/fake_process_probe.py`), verifies transition-only SSE emission (zero duplicate events on steady state), and verifies `GET /api/v1/system/game-process` requires auth and returns `200 OK`.
4. **Quality Gates:** `pytest`, `ruff check`, `mypy`, and `lint-imports` all pass with zero new runtime dependencies.
