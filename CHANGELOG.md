# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [1.4.1] - 2026-12-30

### Fixed
- Populated watcher status fields in `ed-telemetry status` when `/api/v1/status` returns `Status.json`, passed `--no-pager` to `systemctl --user status`, routed bare `-v` to orientation help, handled `KeyboardInterrupt` cleanly (exit `130`), and improved empty diagnostic log output (`#129`).

## [1.4.0] - 2026-12-30

### Added
- Added read-only MCP driving adapter (`src/ed_telemetry/adapters/driving/mcp/server.py`), `[mcp]` optional extra (`mcp>=1.2.0`), `ed-telemetry-mcp` stdio entrypoint, `CAPABILITY_MANIFEST`, offline unit tests (`tests/unit/test_mcp_server.py`), and `docs/reference/mcp_server.md` per `RFC 0033` (`#128`).

## [1.3.1] - 2026-12-30

## [1.3.1] - 2026-12-30

### Added
- Aligned Agent & LLM context (`AGENTS.md`, `.agents/skills/verify-all/SKILL.md`, `run-cli-daemon`, and `verify-game-process-monitor-on-host`) and fixed stale CLI path in `GEMINI.md` per `RFC 0032` (`#126`, `#127`).

## [1.3.0] - 2026-12-30

## [1.3.0] - 2026-12-30

### Added
- Aligned `ed-telemetry` CLI (`cli/main.py`, `cli/ui.py`) with `RFC 0031` (`CLI-01`–`CLI-10`): `help [topic]`, `-V`/`--version`, `--json`/`--plain`/`-q`/`-v`/`--no-color`, `Examples:`/`Docs & Support:` epilog, pure-stdlib UI primitives, and `stderr` + `.local/logs/` error boundary (`#125`).
- Updated `docs/reference/cli_interface.md`.

## [1.2.2] - 2026-12-17

### Fixed
- Guarded `evaluate_process_transition()` against stale `Shutdown` journal events from prior sessions by requiring `last_telemetry_utc >= started_at_utc` before classifying an exit as `STOPPED_CLEAN` (`#123`).

## [1.2.1] - 2026-12-17

### Fixed
- Replaced single-queue competing-consumer SSE streaming with per-subscriber broadcast fan-out in `BufferedQueueAdapter` so concurrent SSE clients never steal events from each other and disconnected clients cannot drop live events ([ADR 0048](architecture/adr/0048_sse_broadcast_fanout_and_keepalive_reaping.md), `#121`, `#122`).
- Added W3C-compliant `: keepalive` SSE comment heartbeats every 15s of idle time on `/api/v1/events/stream` to detect and reap dead sockets promptly.
- Removed the 10-second socket read timeout on long-lived SSE reads in `scripts/verify_game_process_host.py`.

## [1.2.0] - 2026-12-17

### Added
- Added host-side `GameProcessMonitor` with zero-dependency OS probes (`LinuxProcfsProbeAdapter` scanning `/proc/<pid>/cmdline` for native/Proton processes and `WindowsProcessProbeAdapter` via `ctypes` Toolhelp32) ([RFC 0001](architecture/rfcs/0001_game_process_monitor_and_cross_fleet_lifecycle_contract.md), [ADR 0047](architecture/adr/0047_game_process_monitor_and_lifecycle_endpoint.md), [SDD 0039](architecture/designs/0039_game_process_monitor_implementation_design.md), `#120`).
- Added authenticated `GET /api/v1/system/game-process` endpoint (`X-Telemetry-Source: process-monitor`, `X-Telemetry-Plane: system`) and transition-only SSE `telemetry.lifecycle` (`GameProcessStateChanged`) emission.
- Added OpenAPI 3.1 schema, endpoint inventory, HTTP API reference docs, and live host verification harness (`scripts/verify_game_process_host.py`, [SDD 0040](architecture/designs/0040_game_process_monitor_host_verification_design.md)).

## [1.1.0] - 2026-11-09

### Added
- Added SQLite `producer_version` provenance stamping (injected from `__version__`), idempotent `ALTER TABLE` schema migration, `?producer_version=` filtering on `/api/v1/events/query`, and `--version` / `--untagged` flags on `ed-telemetry db prune` ([ADR 0046](architecture/adr/0046_sqlite_producer_version_provenance.md)).

## [1.0.8] - 2026-11-09

### Fixed
- Fixed journal self-rollover storm on active file `mtime` increments by adding a same-path guard (`active.path == current.path`) in `JournalSelector.get_successor()` ([ADR 0045](architecture/adr/0045_prevent_journal_self_rollover_on_mtime_increment.md), `#117`).

## [1.0.7] - 2026-11-09

## [1.0.7] - 2026-11-15

### Added
- Authored [ADR 0044](architecture/adr/0044_installer_post_install_verification_and_ux.md) and [SDD 0038](architecture/designs/0038_installer_post_install_verification_and_ux.md) for installer post-install verification and operator UX (`#116`).
- Added `"db": {"ok": True}` readiness reporting to `/api/v1/system/health` and `/api/v1/health`.
- Added post-install health polling and summary banner (local/LAN URLs, `--allow-insecure` notice, status/log commands) to `packaging/linux/install.sh`.

## [1.0.6] - 2026-11-15

### Fixed
- Configured `install_service()` to launch `ed-telemetry serve --host 0.0.0.0 --allow-insecure` and use `sys.executable` when frozen (`#115`).
- Updated `docs/tutorials/install_and_run_service.md` with the `serve --host 0.0.0.0 --allow-insecure` flags.

## [1.0.5] - 2026-11-15

### Fixed
- Resolved absolute executable path and passed `serve --no-auth` in `install_service()` to fix `systemd` `203/EXEC` startup failure (`#113`).

## [1.0.4] - 2026-11-15

### Fixed
- Made `packaging/linux/install.sh` idempotent across tarball and `uv tool` installs (`rm -f` before extraction + `--force` on `uv tool install`) (`#112`).

## [1.0.3] - 2026-11-15

### Fixed
- Wired `ed-telemetry service {install,start,stop,status,uninstall}` into `CliDrivingAdapter` (`#111`).
- Added `scripts/test_installers.py` to verify Linux/Windows installer artifacts and `service` CLI wiring.

## [1.0.2] - 2026-11-15

### Fixed
- Fixed PyInstaller `ImportError: attempted relative import with no known parent package` by adding `packaging/linux/entrypoint.py` and updating `packaging/linux/ed-telemetry.spec` (`#110`).

## [1.0.1] - 2026-11-15

### Added
- Authored [ADR 0043](architecture/adr/0043_linux_standalone_bundle_and_release_pipeline.md) and [SDD 0037](architecture/designs/0037_linux_standalone_bundle_and_installer.md) for Linux standalone executable bundling (`#109`).
- Added PyInstaller spec (`packaging/linux/ed-telemetry.spec`) and GitHub Actions workflow (`.github/workflows/release-linux.yml`) to build and attach `ed-telemetry-linux-x86_64.tar.gz` on `v*` tags.
- Updated `packaging/linux/install.sh` to download the standalone Linux release tarball or automatically bootstrap `uv` if missing.

## [1.0.0] - 2026-11-15

### Added
- Authored [ADR 0042](architecture/adr/0042_os_service_packaging_single_instance_and_discovery.md) and [SDD 0036](architecture/designs/0036_os_service_packaging_single_instance_and_discovery.md) for OS service packaging, single-instance guard, and LAN discovery (`#107`).
- Implemented `SingleInstanceLock` PID guard in `src/ed_telemetry/bootstrap/lockfile.py`.
- Implemented OS service lifecycle CLI (`install_service`, `control_service` for `systemd --user` and Windows `schtasks`, defaulting to `ed-telemetry --no-auth`) in `src/ed_telemetry/adapters/driving/cli/service.py`.
- Expanded `/api/v1/system/health` and `/api/v1/health` payloads to include `version` and `journal_dir` readiness.
- Added cross-platform installer definitions in `packaging/linux/install.sh` and `packaging/windows/ed-telemetry.iss`.

## [0.12.1] - 2026-11-09

### Fixed
- Routed canonical `/api/v1/status` endpoint directly to `Status.json` cockpit telemetry (`GetLatestGameStatusPort`), correcting a routing regression where it formerly resolved to watcher operational metrics (`#106`).
- Retained `/api/v1/status/game` as a backward-compatible alias and ensured `/api/v1/system/watcher` strictly serves watcher operational status (`#106`).


## [0.12.0] - 2026-11-09

### Changed
- Strictly quarantined the **Journal Plane** (`/api/v1/journal/*`) to Frontier Developments `Journal.*.log` records, isolating `/api/v1/journal/events` to strictly journal topics with mandatory `WHERE topic NOT LIKE 'telemetry.%'` SQL filtering (ADR 0041, SDD-035, #105).
- Realigned multi-topic ingestion queries to canonical **Events Plane** endpoint `/api/v1/events/query` (with legacy alias `/api/v1/events`) (ADR 0041, SDD-035, #105).
- Realigned outbound transmission queue drain to canonical `/api/v1/events/queue` (with legacy alias `/api/v1/events/buffer`) (ADR 0041, SDD-035, #105).
- Realigned unified real-time SSE stream to canonical `/api/v1/events/stream` (with legacy alias `/api/v1/stream`) (ADR 0041, SDD-035, #105).
- Maintained 100% backward-compatibility aliases for `/api/v1/journal/query`, `/api/v1/journal/queue`, and `/api/v1/journal/stream` (ADR 0041, SDD-035, #105).

### Documentation
- Authored ADR 0041: Journal Plane Isolation and Events Plane Taxonomy Realignment (`architecture/adr/0041_journal_plane_isolation_and_events_plane_taxonomy.md`).
- Authored SDD-035: Journal Plane Isolation and Events Plane Implementation (`architecture/designs/0035_journal_and_events_plane_separation.md`).
- Updated OpenAPI 3.1 specification (`architecture/api/openapi.yaml`), endpoint inventory (`architecture/api/endpoint_inventory.md`), and Diátaxis operator manuals.


## [0.11.0] - 2026-11-09

### Added
- Emitted `telemetry.file_delta` stream notifications for journal lifecycle binding (`action: "created"`) and multi-part rollover rotations (`action: "rollover"`) on `/api/v1/stream` and `/api/v1/journal/stream` (ADR 0040, #104).

### Documentation
- Authored ADR 0040: Journal Lifecycle and Part Rollover File Delta Stream Events (`architecture/adr/0040_journal_lifecycle_file_delta_events.md`) detailing the claim-check notification pattern for journal rotations without payload bloating (ADR 0040, #104).
- Updated operator reference manual (`docs/reference/http_api_endpoints.md`) with SSE stream payload contracts for journal file deltas (ADR 0040, #104).


## [0.10.0] - 2026-11-09

### Added
- Lightweight Server-Sent Events (SSE) push notification stream (`telemetry.file_delta`) on `/api/v1/stream` and `/api/v1/journal/stream` for companion status and auxiliary snapshot files (ADR 0039, SDD-034, #103).
- Implemented claim-check notification pattern broadcasting `target`, `action`, and `raw_hash` metadata over the event stream with zero payload bloat (ADR 0039, SDD-034, #103).

### Documentation
- Updated OpenAPI 3.1 specification (`architecture/api/openapi.yaml`), endpoint analysis inventory (`architecture/api/endpoint_inventory.md`), and operator manual (`docs/reference/http_api_endpoints.md`) documenting `telemetry.file_delta` events (ADR 0039, #103).

## [0.9.0] - 2026-11-08

### Added
- Resource-first canonical REST and SSE endpoint taxonomy (`/api/v1/state`, `/api/v1/state/heartbeat`, `/api/v1/status`, `/api/v1/snapshots`, `/api/v1/journal/*`, `/api/v1/system/*`) organizing telemetry by resource plane (ADR 0038, SDD-033, #101).
- In-memory state synchronization heartbeat (`GET /api/v1/state/heartbeat`) delivering sub-200 byte state sequence counters and content hashes for drift detection (ADR 0038, SDD-033, #101).
- Inbound driving ports `GetTelemetryStatePort` and `GetStateHeartbeatPort` with atomic monotonic `StateSequenceTracker` (ADR 0038, SDD-033, #101).
- Storage source transparency headers `X-Telemetry-Source: memory-buffer | sqlite-wal` and `X-Telemetry-Plane: state | status | snapshots | journal | system` injected across all HTTP responses (ADR 0038, SDD-033, #101).
- Weak `ETag` negotiation and HTTP `304 Not Modified` caching on `/api/v1/state` and `/api/v1/state/heartbeat` via `If-None-Match` (ADR 0038, SDD-033, #101).
- Ingestion watcher snapshot preloading on daemon startup with `is_live_session` freshness indicators distinguishing preloaded state from active gameplay mutations (ADR 0038, SDD-033, #101).
- Architectural CI compliance gate `test_api_standards.py` enforcing route regex pattern conformance and 1:1 OpenAPI specification synchronization (ADR 0038, SDD-033, #101).

### Deprecated
- Legacy route aliases (`/telemetry/head`, `/status/game`, `/events`, `/events/buffer`, `/stream`, `/health`, `/diagnostics/logs`, `/control/watch`) marked deprecated in favor of canonical resource-first endpoints, retained with 100% backward compatibility until v1.0.0 (ADR 0038, #101).

### Documentation
- Updated OpenAPI 3.1 contract (`architecture/api/openapi.yaml`), endpoint analysis inventory (`architecture/api/endpoint_inventory.md`), HTTP reference manual (`docs/reference/http_api_endpoints.md`), runbooks (`docs/how-to/`), and root README (ADR 0038, #101, #102).

## [0.8.1] - 2026-11-08

### Fixed
- Resolved `latest_journal_event` in `GET /api/v1/telemetry/head` directly from the active journal file tail via $O(1)$ reverse block seek, eliminating historical SQLite backfill distortion during startup (ADR 0037, #99).
- Added `read_active_journal_tail()` to `WatcherPort` protocol and `FileSystemWatcher` adapter.
- Made `id` nullable on `TelemetryRecordDTO` to represent unpersisted live disk events safely across API boundaries.

## [0.8.0] - 2026-11-04

### Added
- Dedicated non-destructive `GET /api/v1/telemetry/head` endpoint returning point-in-time consolidated ambient state (latest journal event, active `Status.json`, and registered snapshots) in a single HTTP round-trip (ADR 0036, SDD-032, #98).
- Implemented `GetTelemetryHeadUseCase` and `GetTelemetryHeadPort` domain driving contracts wired into composition root.
- Added bidirectional query ordering (`?order=asc|desc`) to `GET /api/v1/events` enabling $O(1)$ reverse queries for recent events without ring buffer popping (ADR 0036, SDD-032, #98).

## [0.7.0] - 2026-10-28

### Added
- Formulated default indefinite persistence retention policy with opt-in retention governance for development and low-resource environments (ADR 0034, SDD-031).
- Added administrative `ed-telemetry db` subcommand family (`status`, `prune`, `vacuum`) for database inspection and maintenance (ADR 0034, SDD-031).
- Added opt-in retention enforcement flags `--retention-days <N>` and `--retention-max-records <N>` to `ed-telemetry serve` with startup pruning and safe shutdown guarantees (ADR 0034, SDD-031).
- Implemented `GetDatabaseStatsUseCase` and `MaintainDatabaseUseCase` driving ports and interactors wired into composition root.

## [0.6.6] - 2026-10-27

### Fixed
- Handled socket binding address collision (`errno.EADDRINUSE`) cleanly on `ed-telemetry serve` with actionable diagnostic and remediation steps instead of an unhandled traceback (#94).


## [0.6.5] - 2026-10-27

### Added
- Dynamic credential hot-reloading via cached file `mtime` watch (`DynamicCredentialProvider`) allowing zero-downtime key rotation (`auth keygen --force`) without daemon restart (ADR 0033, #89).
- Added `--api-key` argument to `ed-telemetry stream` and `ed-telemetry tail` subparsers for explicit token passing (#90).
- Actionable interactive shell activation guidance (`source ~/.bashrc` or `export ED_API_KEY="..."`) on `ed-telemetry auth keygen --register-env` (#91).



## [0.6.4] - 2026-10-27

### Fixed
- Injected resolved API key credentials into outbound HTTP daemon requests (`stream`, `status`, `logs`) and improved HTTP error diagnostics (ADR 0029, #87).

## [0.6.3] - 2026-10-27

### Added
- Non-loopback network binding authentication enforcement failing fast on startup (code 1) when `--host` is bound to external or unspecified interfaces (`0.0.0.0`, LAN IPs) without an API key (ADR 0032, SDD-030, #83).
- Added `--allow-insecure` flag to `ed-telemetry serve` permitting explicit unauthenticated non-loopback operation with prominent console security warnings (ADR 0032, SDD-030, #83).
- Root CLI `-v` and `--version` flags resolving installed package version via standard library `argparse` `action="version"` (ADR 0031, SDD-029, #84).
- Actionable credential generation guidance when `ed-telemetry auth show` is invoked in unauthenticated mode across both human console text and `--json` outputs (ADR 0031, SDD-029, #84).

## [0.6.2] - 2026-10-26

### Added
- Resource starvation guardrails clamping `?limit=` parameters to `[1, 500]` on `/api/v1/events` and `/api/v1/diagnostics/logs` (ADR 0030, SDD-028, #78).
- Atomic SSE connection throttling (`max_sse_clients = 16`) on `/api/v1/stream` returning `HTTP 429 Too Many Requests` (RFC 7807 problem details) when client connection ceiling is exceeded (ADR 0030, SDD-028, #78).

### Documentation
- Updated `architecture/research/journal_and_snapshot_filename_spec.md` to include `ShipLocker.json` in Section 3.1 inventory table and Section 5.2 membership set (#76).

## [0.6.1] - 2026-10-26

### Added
- Local storage permissions hardening enforcing POSIX `0700` directory and `0600` file permissions on `telemetry.db` and rotating application logs (ADR 0029, SDD-027, #77).
- Perimeter Network Guarding enforcing pre-shared API keys via constant-time verification (`hmac.compare_digest`) across Bearer header, `X-API-Key`, and query parameters (ADR 0029, SDD-027, #77).
- Strict CORS governance replacing wildcard `*` with configurable allowed origins and `OPTIONS` preflight handling (ADR 0029, SDD-027, #77).
- CLI `auth` subcommands (`keygen`, `show`, `revoke`) with CSPRNG token standard (`ed_sec_<48-hex-chars>`) and automatic environment registration for Linux shell rc and Windows user environment (ADR 0029, SDD-027, #77).
- Operating system host path sanitization masking user home directories (`~`) in serialized API responses (ADR 0029, SDD-027, #77).
- Automated boundary leak detection test scanning source files against API token patterns (ADR 0029, SDD-027).


## [0.6.0] - 2026-10-26

### Added
- Added `stream` as canonical CLI driving adapter subcommand for continuous SSE domain event feed (`/api/v1/stream`), while retaining `tail` as backwards-compatible alias (ADR 0028, SDD-026).
- Added `-f` / `--follow` flag to `ed-telemetry events` dispatching into the live event stream.
- Added `-f` / `--follow` flag to `ed-telemetry logs` implementing zero-dependency rotating disk log tailing (`_tail_disk_logs`) with level filtering and JSON support (ADR 0028, SDD-026).
- Documented canonical CLI commands and flag behaviors across Diátaxis operational manual (`docs/how-to/run_cli_daemon.md`) and technical reference (`docs/reference/cli_interface.md`).


## [0.5.0] - 2026-10-25

### Added
- Zero-dependency CLI daemon probing (`_probe_daemon`) detecting online background daemon via `/api/v1/health`.
- Informative 12-factor daemon startup banner on `ed-telemetry serve` displaying bound network interfaces, discovered journal folder, resolution source strategy, active journal file, and API base URL (ADR 0027, SDD-025).
- Fast-fail startup validation exiting with code 1 and actionable diagnostic remediation when path discovery fails (ADR 0027, SDD-025).
- New CLI flag options `--journal-dir`, `--db-path`, and `--poll-interval` on `serve` with complete environment variable precedence (`ED_JOURNAL_DIR`, `ED_DB_PATH`, `ED_POLL_INTERVAL`, `ED_HTTP_HOST`, `ED_HTTP_PORT`, `ED_LOG_LEVEL`, `ED_LOG_FILE`).
- Diátaxis operator documentation updates in `docs/how-to/run_cli_daemon.md` and `docs/reference/cli_interface.md`.

### Fixed
- Anchored default SQLite persistent storage to canonical OS data paths (`resolve_default_db_path()`), utilizing `%LOCALAPPDATA%\ed-telemetry\telemetry.db` on Windows and `${XDG_DATA_HOME:-~/.local/share}/ed-telemetry/telemetry.db` on Linux, eliminating cwd littering and database fragmentation (#69).
- Resolved `FileSystemWatcher.journal_dir` lazy path discovery when uninitialized, and enabled `GetWatcherStatusUseCase` to dynamically extract the chronologically active journal filename (#68).
- Implemented hybrid offline disk fallback in `ed-telemetry logs` to read rotating log entries from `resolve_default_log_path()` on disk when daemon is offline (#70).
- Implemented hybrid offline streaming fallback in `ed-telemetry tail` to initiate a standalone `FileSystemWatcher` streaming lifecycle when background daemon is offline (#67).
- Preserved strict hexagonal import linter boundary contracts by isolating cross-platform path resolution in `ed_telemetry.adapters.paths`.


## [0.4.0] - 2026-10-25

### Added
- Zero-dependency HTTP REST and SSE API server (`src/ed_telemetry/adapters/driving/api/server.py`) serving live telemetry streams, snapshot sync, and RFC 7807 problem details error bubbling (ADR 0020, ADR 0024, SDD-018, SDD-022).
- Zero-framework CLI driving adapter (`src/ed_telemetry/adapters/driving/cli/main.py`) providing `serve`, `status`, `events`, `logs`, and `tail` subcommands (ADR 0024, SDD-022).
- Thread-safe SQLite persistence adapter in WAL mode (`src/ed_telemetry/adapters/driven/persistence/sqlite_adapter.py`) implementing fan-out disk storage and historical queries (ADR 0020, SDD-018).
- Real-time diagnostic log ring buffer (`src/ed_telemetry/adapters/driven/logging/buffer.py`) and endpoint `GET /api/v1/diagnostics/logs` for remote telemetry health monitoring (ADR 0025, SDD-023).
- Operational and error event bubbling (`WatcherAuditEventDTO`) into live SSE stream under topic `telemetry.audit` (ADR 0025, SDD-023).
- Cross-platform rotating log path resolution with 5 MB $\times$ 3 rotation across Windows and Linux (ADR 0025, SDD-023).
- Comprehensive test doubles (`tests/doubles/fake_adapters.py`) and Wine Windows NT integration test suite (`scripts/run_wine_tests.sh`).

## [0.3.0] - 2026-10-09

### Changed
- Refactored entire codebase topology from legacy flat `packages/` monorepo to Pure Hexagonal `src/` layout (`src/{domain,services,infrastructure,interfaces}`) and satellite `sdk/` governed by ADR 0012 and SDD-010.
- Migrated namespaces: `ed_domain` -> `domain`, `ed_services`/`ed_app` -> `services`, `ed_watcher` -> `infrastructure.watcher`, `ed_egress` -> `infrastructure.egress`, `ed_cli` -> `interfaces.cli`, `ed_sdk` -> `sdk`.
- Reconfigured single-package discovery in `pyproject.toml` (`where = ["src"]`) and updated entrypoints and import-linter boundary contracts.
- Updated all verification harnesses (`scripts/verify.py`, `scripts/run_wine_tests.sh`, `scripts/print_dependency_graph.py`) to target the Pure Hexagonal topology.
- Formally superseded layout sections of ADR 0001 and ADR 0002 with ADR 0012.

### Added
- Architectural research on Frontier Developments telemetry file specifications (`architecture/research/journal_and_snapshot_filename_spec.md`) documenting canonical regex patterns, Horizons/Odyssey naming variances, and part rollover semantics.
- Telemetry metadata specification (`architecture/research/target_files_metadata_spec.md`) detailing software/build context (`Fileheader`), account identification (`Commander.FID`), and snapshot envelope attributes.
- Reference implementation analysis of EDMarketConnector (`architecture/notes/edmarketconnector_journal_analysis.md`) analyzing journal discovery, JSONL stream consumption, and read-only file semantics.
- Pre-ADR architectural planning document (`architecture/notes/pre_adr_file_presence_freshness_detection.md`) defining the File Presence & Freshness Detection (FPFD) phase, unified hybrid event drivers, and consolidated `FileIngestionEvent` / `WatcherAuditEvent` models.
- Native dual-OS GitHub Actions CI workflow executing `scripts/verify.py` against both `ubuntu-latest` and `windows-latest` across Python 3.11 and 3.12 (ADR 0005).
- Binary ABI memory validation test suite (`tests/unit/test_windows_simulant.py`) verifying Microsoft Win32 GUID memory struct alignment and `FOLDERID_SavedGames` byte literal fidelity on Linux.
- Local Wine simulation environment setup script (`scripts/setup_wine_simulant.sh`) provisioning isolated prefix (`.cache/winepfx/`) with official Windows Python 3.11 embeddable package without root privilege.
- Wine test launcher (`scripts/run_wine_tests.sh`) executing Windows path discovery strategies under native Windows Python via Wine.
- Diátaxis How-To developer runbook (`docs/how-to/test_cross_platform_locally.md`) detailing cross-platform verification and Wine simulation procedures.
- Active journal candidate selection and sorting engine (`packages/ed_watcher/selector.py`) implementing lexicographical sorting, part rollover ordering, and stream positioning modes (`StreamPosition`, `JournalCandidate`, `JournalSelector`) governed by ADR 0006 and SDD-004.
- Use case specification for stream positioning and ingestion modes (`architecture/use-cases/0003_stream_positioning_and_ingestion_modes.md`) and Diátaxis Reference guide (`docs/reference/watcher_journal_selector.md`).
- Status and auxiliary snapshot file identification subsystem (`packages/ed_watcher/snapshots/`) providing canonical snapshot definitions, case-normalization lookups, and registry tracking (`SnapshotCandidate`, `SnapshotRegistry`, `SnapshotIdentifier`) governed by ADR 0007 and SDD-005.
- Diátaxis Reference documentation for snapshot identification and casing normalization (`docs/reference/watcher_snapshot_identifier.md`).
- Unified file ingestion engine, reactive reactor loop, and audit telemetry system (`packages/ed_watcher/engine/`) implementing non-blocking streaming (`JournalTailer`), zero-byte atomic truncation guards (`SnapshotReader`), and hybrid inotify/fallback ticker scheduling (`WatcherReactor`, `WatcherIngestReceiver`) governed by ADR 0008 and SDD-006.
- Ingestion telemetry models (`FileIngestionEvent`, `WatcherAuditEvent`, `FileKind`, `WatcherAuditAction`) and stream state context (`JournalStreamContext`, `SnapshotFreshnessTracker`).
- Diátaxis Reference documentation for watcher engine and reactor loop (`docs/reference/watcher_engine.md`).
- Extended Wine Windows NT test suite (`scripts/run_wine_tests.sh`) covering path discovery, journal selection, snapshot identification, and reactive ingestion engine execution.
- Formal driving port protocol contract (`packages/ed_domain/ports/watcher.py`) adding `register_event_handler`, `register_audit_handler`, and handler callable types (`IngestionEventHandler`, `AuditEventHandler`) governed by ADR 0009 and SDD-007.
- Concrete driving adapter implementation (`packages/ed_watcher/watcher.py`) with `FileSystemWatcher` managing background daemon worker threads, auto-discovery path resolution, exception shielding, and deterministic join on shutdown.
- Updated composition root (`packages/ed_app/bootstrap.py`) wiring `FileSystemWatcher` into `TelemetryEngine`.
- Comprehensive unit test suite (`tests/unit/test_watcher_adapter.py`) and Windows NT Wine runner test step verifying asynchronous watcher dispatch and thread lifecycle.
- Diátaxis Reference documentation for `FileSystemWatcher` (`docs/reference/watcher_filesystem_adapter.md`).
- Developer integration guide with copy-pasteable runnable code patterns (`architecture/notes/watcher_developer_integration_guide.md`).
- Application Service Layer architecture, base protocols, and boundary invariants (`packages/ed_app/`) implementing pure `DataTransferObject` protocol, `BaseApplicationService` protocol, `ApplicationContext` container, and `ApplicationServiceError` hierarchy governed by ADR 0010 and SDD-008.
- Boundary enforcement contracts via `import-linter`: Invariant G (infrastructure adapter isolation forbidding driving surfaces and services from importing `ed_watcher`/`ed_egress`), Invariant D (downward layering), and Invariant C (protocol neutrality).
- Diátaxis Reference documentation for application scaffolding (`docs/reference/application_scaffolding.md`) and Diátaxis How-To developer runbook (`docs/how-to/add_application_service.md`).
- Onboarded `WatcherService` (`packages/ed_app/services/watcher.py`) and `WatcherStatusDTO` (`packages/ed_app/dto/watcher.py`) to the Application Service Layer, exposing watcher state and lifecycle through `WatcherPort` without adapter coupling governed by ADR 0011 and SDD-009.
- Updated `build_application_context()` composition root in `packages/ed_app/bootstrap.py` wiring `WatcherService` into `ApplicationContext`.
- Extended test suites (`tests/unit/test_application_scaffolding.py`, `tests/unit/test_watcher_service.py`) and Wine Windows runner (`scripts/run_wine_tests.sh`) validating side-effect-free context construction and watcher service execution under Windows NT.


## [0.2.0] - 2026-10-06

### Added
- Architectural baseline and modular monorepo package scaffolding under `packages/` (`ed_domain`, `ed_watcher`, `ed_egress`, `ed_sdk`, `ed_app`).
- Machine-enforced boundary contracts: Invariant A (Domain I/O purity), Invariant B (SDK runtime isolation), and layered dependencies via `import-linter`.
- Composition root bootstrapper (`packages/ed_app/bootstrap.py`) providing side-effect-free engine assembly.
- Minimal walking skeleton stubs for `WatcherPort`, `EgressPort`, `TelemetryEngine`, and CLI smoke test runner.
- Two-tier verification pipeline: Tier 1 (`pre-commit` local git hooks) and Tier 2 (`scripts/verify.py` and GitHub Actions CI matrix for Python 3.11 and 3.12).
- Release lifecycle protection hook (`scripts/guard_release_branch.py`) restricting `bump-my-version` execution strictly to the `main` branch.
- On-demand AST dependency and boundary graph inspector (`scripts/print_dependency_graph.py`) using `grimp`.
- Diátaxis How-To developer guide for local verification, automated testing, and AST graph inspection.
