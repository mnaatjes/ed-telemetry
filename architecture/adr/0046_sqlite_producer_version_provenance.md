---
title: "ADR 0046: SQLite Producer Version Provenance, Query Filtering, and Version-Targeted Pruning"
tags: ["architecture", "adr", "sqlite", "provenance", "cli", "api"]
created_at: "2026-12-14"
last_updated_at: "2026-12-14"
status: "accepted"
---

# ADR 0046: SQLite Producer Version Provenance, Query Filtering, and Version-Targeted Pruning

## Context

During live LAN dogfooding of `ed-telemetry` with `ed-event-client`, Issue `#117` (ADR 0045) exposed an $O(N^2)$ journal self-rollover replay storm in `ed-telemetry <= 1.0.7` that inflated `telemetry.db` to ~1.71 GB (`2,250,939` rows). Because persisted rows in `telemetry_events` did not record the emitting `ed-telemetry` daemon version:

1. Operators could not isolate or prune rows emitted by a specific buggy release without guessing approximate UTC timestamps.
2. Downstream analytical consumers (such as `ed-state-client` corpus miners and `ed-integration-smoke` replay scripts) could not filter `/api/v1/events/query` by emitter version to guarantee clean empirical datasets.

`ed-telemetry` already maintains a single authoritative runtime version string (`__version__`) in `src/ed_telemetry/__init__.py`, automatically kept in lockstep with `pyproject.toml` by `bump-my-version`.

## Decision

1. **Schema & Idempotent Migration (`SqlitePersistenceManager`):**
   - Add a nullable `producer_version TEXT` column to `telemetry_events`.
   - On startup, inspect `PRAGMA table_info(telemetry_events)` and execute `ALTER TABLE telemetry_events ADD COLUMN producer_version TEXT` if absent, followed by `CREATE INDEX IF NOT EXISTS idx_telemetry_producer_version ON telemetry_events(producer_version)`.
   - Existing pre-migration rows remain intact with `producer_version = NULL`.
2. **Hexagonal Constructor Injection (`container.py` → SQLite Adapters):**
   - Inject `producer_version=__version__` from the composition root (`container.py`) into `SqliteEgressAdapter` and `SqliteRepositoryAdapter`.
   - Using `__version__` directly guarantees compatibility across editable installs, wheels, and frozen PyInstaller standalone binaries without runtime package-metadata hook failures.
3. **DTOs & HTTP Query Filtering (`/api/v1/events/query`):**
   - Add optional `producer_version: str | None = None` to `TelemetryRecordDTO` and `TelemetryQueryDTO`.
   - Parse optional `?producer_version=<ver>` on `/api/v1/events/query` (and legacy `/api/v1/events`) and serialize `producer_version` in every returned record JSON object.
4. **Version-Targeted & Legacy Pruning (`ed-telemetry db prune`):**
   - Extend `TelemetryRepositoryPort.prune_events()` and `MaintainDatabasePort.maintain()` with `producer_version: str | None = None` and `untagged_only: bool = False`.
   - Expose `--version <VER>` (deletes rows where `producer_version = ?`) and `--untagged` (deletes legacy rows where `producer_version IS NULL`) on `ed-telemetry db prune`.

## Consequences

### Positive

- **Zero Extra Release Ceremony:** `bump-my-version` already updates `src/ed_telemetry/__init__.py`, so every future release automatically stamps its exact version onto persisted rows.
- **Surgical Post-Mortem Cleanup:** Operators can quarantine or delete rows from any faulty release (`ed-telemetry db prune --version 1.0.8 --vacuum`) or clear pre-provenance legacy rows (`ed-telemetry db prune --untagged --vacuum`).
- **Clean Analytical Queries:** Downstream clients can query `/api/v1/events/query?producer_version=1.0.9` to exclude legacy or pre-fix data.
- **Zero-Downtime Upgrade:** Existing `telemetry.db` files migrate seamlessly in-place on daemon restart.

### Negative

- Adds ~6–8 bytes per row plus one B-tree index on `producer_version` in `telemetry.db` (negligible relative to JSON payloads).
- Existing pre-`1.0.9` rows cannot be retroactively attributed to specific older versions and remain `NULL` (handled via `--untagged`).
