---
title: "ADR 0045: Prevent Journal Self-Rollover on Active File mtime Increment"
tags: ["architecture", "adr", "madr", "watcher", "bugfix", "selector", "ed-telemetry"]
created_at: "2026-12-14"
last_updated_at: "2026-12-14"
status: "accepted"
---

# ADR 0045: Prevent Journal Self-Rollover on Active File `mtime` Increment

- **Status:** `accepted`
- **Date:** 2026-12-14
- **Deciders:** Repository Owner (`mnaatjes`), Engineering Architecture Agent
- **GitHub Issue:** `mnaatjes/ed-telemetry#117`
- **Related Documents:**
  - `architecture/adr/0006_active_journal_candidate_selection_and_sorting.md`
  - `architecture/adr/0008_file_ingestion_io_freshness_and_concurrency.md`
  - `architecture/adr/0040_journal_lifecycle_file_delta_events.md`

---

## 1. Context and Problem Statement

Live LAN telemetry observation against `ed-telemetry v1.0.7` (via `ed-event-client v0.1.1` `TelemetryAuditEvent`) revealed a severe defect in active journal succession (`#117`):

Every time *Elite Dangerous* appends a new JSON line to the currently active journal file, the watcher emits a false `PART_ROLLOVER` rotating the file **to itself**, closes the file handle, and re-binds the **exact same file** at byte offset `0` (`StreamPosition.HEAD`):

```text
TelemetryAuditEvent action='part_rollover', detail='Rotated from Journal.2026-12-13T200114.01.log to Journal.2026-12-13T200114.01.log'
TelemetryAuditEvent action='selected', detail='Bound active journal stream (part=1, position=head)'
```

### Root Cause

1. `JournalCandidate` (`src/ed_telemetry/adapters/driven/watcher/selector.py:34-67`) defines a composite ordering key `sort_key = (timestamp, part, mtime)` per ADR 0006 so that `mtime` breaks ties between distinct files with identical parsed `(timestamp, part)`.
2. `JournalSelector.get_successor(current)` (`selector.py:185-195`) re-scans the journal directory, instantiates a fresh `JournalCandidate` (`active`) with the updated OS `mtime`, and checks:
   ```python
   if active > current:
       return active
   ```
3. Because `get_successor()` never checks whether `active.path == current.path`, any write to the currently tailed journal file increases `active.mtime > current.mtime`, making `active > current` evaluate to `True` for the **same file**.
4. `WatcherReactor._check_and_handle_rollover()` (`reactor.py:182-203`) then closes the handle and re-opens the same file at `StreamPosition.HEAD`, causing an $O(N^2)$ disk re-read, duplicate SQLite persistence writes, duplicate SSE fan-out, and spurious `PART_ROLLOVER` / `SELECTED` / `telemetry.file_delta` emissions on every single journal write.

---

## 2. Decision Drivers

- **Preserve ADR 0006 Tie-Breaking Semantics:** Keeping `mtime` as the tie-breaker in `JournalCandidate.sort_key` remains valid when comparing *two distinct files* during initial discovery (`get_active_journal()`).
- **Zero Self-Rollover:** A file on disk must **never** be returned as its own successor by `JournalSelector.get_successor()`.
- **Minimal, Surgical Fix:** Isolate the fix to `JournalSelector.get_successor()` (plus a defensive identity guard if appropriate) with deterministic offline regression tests.

---

## 3. Considered Options

### Option 1: Guard `get_successor()` Against Same-Path Identity Before Comparing `active > current` (Recommended)

In `src/ed_telemetry/adapters/driven/watcher/selector.py`:

```python
def get_successor(self, current: JournalCandidate) -> JournalCandidate | None:
    active = self.get_active_journal()
    if active is None:
        return None
    if active.path == current.path:
        return None
    if active > current:
        return active
    return None
```

- Preserves `sort_key = (timestamp, part, mtime)` for comparing distinct files.
- Guarantees that `mtime` increments on the currently active file **never** trigger a rollover.
- Genuinely newer files (higher filename `timestamp`, higher `part` number, or a distinct newer file) continue to trigger rollover cleanly.

### Option 2: Remove `mtime` From `JournalCandidate.sort_key`

- **Rejected:** Reverses ADR 0006 tie-breaking semantics for legacy/ambiguous filenames where `mtime` is needed to pick the newest distinct candidate.

---

## 4. Decision Outcome

**Chosen Option:** **Option 1 — Path-Identity Guard in `JournalSelector.get_successor()`.**

### Consequences

#### Positive Consequences
- **Eliminates $O(N^2)$ Replay Storm:** Active journal tailing advances monotonically from EOF without re-reading byte `0` on every write.
- **Eliminates Spurious Control-Plane Noise:** `PART_ROLLOVER`, `SELECTED`, and `telemetry.file_delta` fire strictly on genuine journal creation or part rotation.
- **Reduced Disk I/O & SQLite Churn:** Stops redundant writes and SSE broadcasts per game event.

#### Negative Consequences
- **None.**

---

## 5. Implementation & Test Touchpoints (Upon Approval)

1. `src/ed_telemetry/adapters/driven/watcher/selector.py` *(Modify)* — Add `if active.path == current.path: return None` guard in `JournalSelector.get_successor()`.
2. `tests/` *(Modify/Create)* — Add regression unit tests proving:
   - Appending bytes / advancing `mtime` on the active journal file causes `get_successor()` to return `None` and `WatcherReactor.step_once()` emits zero `PART_ROLLOVER` audits and tails only the newly appended bytes.
   - Creating a genuinely newer journal file (next `part` or newer `timestamp`) still triggers drain-before-switch rollover cleanly.
3. `CHANGELOG.md` *(Modify)* — Record bugfix referencing `#117` and ADR 0045.
