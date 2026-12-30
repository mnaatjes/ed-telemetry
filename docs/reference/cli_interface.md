---
title: "CLI Command Reference"
tags: ["reference", "cli", "commands", "arguments"]
created_at: "2026-10-25"
last_updated_at: "2026-12-30"
---

# CLI Command Reference

This reference details the subcommands, command-line arguments, environment configurations, and POSIX exit codes of the `ed-telemetry` CLI adapter (`ed_telemetry.adapters.driving.cli.main`).

---

## 1. Top-Level Command Syntax

```bash
ed-telemetry [subcommand] [options]
```

When invoked with no arguments or `--help`, the CLI displays command assistance and exits with code `0`. Use `ed-telemetry help [subcommand]` for subcommand help.

Global flags: `-V`/`--version`, `--json`, `--plain`, `-q`/`--quiet`, `-v`/`--verbose`, `--no-color`.

---

## 2. Subcommands

### 2.1 `serve`
Runs the background telemetry ingestion daemon, SQLite WAL event persistence, and HTTP/SSE API server.

```bash
ed-telemetry serve [--host HOST] [--port PORT] [--log-level LEVEL] [--log-file PATH] [--journal-dir PATH] [--db-path PATH] [--poll-interval SEC] [--retention-days DAYS] [--retention-max-records RECORDS]
```

#### Arguments
| Argument | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `--host` | `str` | `127.0.0.1` | Network interface to bind for HTTP/SSE server (fallback: `$ED_HTTP_HOST`). |
| `--port` | `int` | `8080` | Port number for HTTP/SSE server (fallback: `$ED_HTTP_PORT`). |
| `--log-level` | `str` | `INFO` | Root logging level (fallback: `$ED_LOG_LEVEL`). |
| `--log-file` | `Path \| None` | `None` | Path to rotating log file (fallback: `$ED_LOG_FILE` or OS default). |
| `--journal-dir` | `Path \| None` | `None` | Explicit path to journal folder (fallback: `$ED_JOURNAL_DIR` or auto-discovery). |
| `--db-path` | `Path \| None` | `None` | SQLite database file path (fallback: `$ED_DB_PATH` or OS canonical data path). |
| `--poll-interval` | `float \| None` | `None` | Watcher poll interval in seconds (fallback: `$ED_POLL_INTERVAL` or OS default). |
| `--retention-days` | `int \| None` | `None` | Opt-in retention policy: prune events older than $N$ days on startup (fallback: `$ED_RETENTION_DAYS`). |
| `--retention-max-records` | `int \| None` | `None` | Opt-in retention policy: FIFO limit retaining newest $N$ events on startup (fallback: `$ED_RETENTION_MAX_RECORDS`). |

---

### 2.2 `status`
Inspects operational state of the telemetry watcher or player cockpit. Automatically probes for an active daemon on `http://127.0.0.1:8080/api/v1/status` (or configured host/port) to report live `is_active: true` status, falling back to local inspection when offline.

```bash
ed-telemetry status [target] [--json]
```

#### Arguments
| Argument | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `target` | `str \| None` | `None` | Optional target to inspect. Allowed value: `game` (queries `Status.json`). |
| `--json` | `flag` | `False` | Output payload as structured JSON to stdout. |

---

### 2.3 `events`
Queries historical telemetry events persisted to SQLite, or follows live events in real time.

```bash
ed-telemetry events [--topic TOPIC] [--since-id ID] [--limit N] [-f | --follow] [--json]
```

#### Arguments
| Argument | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `--topic` | `str \| None` | `None` | Filter by topic (e.g. `telemetry.journal`, `telemetry.status`, `telemetry.audit`). |
| `--since-id` | `int \| None` | `None` | Retrieve events strictly newer than given sequential database ID. |
| `--limit` | `int` | `20` | Maximum number of records to return. |
| `-f`, `--follow`| `flag` | `False` | Continuously stream new events (dispatches to `stream`). |
| `--json` | `flag` | `False` | Output payload as structured JSON to stdout. |

---

### 2.4 `logs`
Inspects diagnostic application logs. When a background daemon is running, queries its in-memory ring buffer via `GET /api/v1/diagnostics/logs`. When offline, falls back to parsing recent lines from the rotating log file on disk (`resolve_default_log_path()`). When invoked with `--follow` / `-f`, continuously streams new log lines from the disk file.

```bash
ed-telemetry logs [--level LEVEL] [--limit N] [-f | --follow] [--json]
```

#### Arguments
| Argument | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `--level` | `str \| None` | `None` | Minimum log severity to return (`DEBUG`, `INFO`, `WARNING`, `ERROR`). |
| `--limit` | `int` | `50` | Maximum number of log records to return. |
| `-f`, `--follow`| `flag` | `False` | Continuously follow rotating disk log file (`tail -f` behavior). |
| `--json` | `flag` | `False` | Output payload as structured JSON to stdout. |

---

### 2.5 `stream`
Follows live telemetry events and error bubbling from the egress stream (`/api/v1/stream` via SSE). When offline, activates a local standalone `FileSystemWatcher` streaming lifecycle.

```bash
ed-telemetry stream [--topic TOPIC] [--api-key KEY] [--json]
```

#### Arguments
| Argument | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `--topic` | `str \| None` | `None` | Filter stream by topic (e.g. `telemetry.audit`, `telemetry.journal`). |
| `--api-key` | `str \| None` | `None` | Pre-shared API key for authenticated streaming. |
| `--json` | `flag` | `False` | Output events as one JSON line per event. |

---

### 2.6 `tail`
Backwards-compatible alias for `stream`. Follows live telemetry events and error bubbling from the egress stream.

```bash
ed-telemetry tail [--topic TOPIC] [--api-key KEY] [--json]
```

---

### 2.7 `auth`
Manages pre-shared API keys and environment credentials for perimeter network protection.

```bash
ed-telemetry auth {keygen,show,revoke} [options]
```

#### Subcommands
* `keygen`: Generate a new CSPRNG API key (`ed_sec_` + 48 hex characters). Options: `--force` (overwrite existing credentials file), `--register-env` (persist to shell rc or Windows environment), `--json`.
* `show`: Display currently resolved API key and configuration source (`--json` supported).
* `revoke`: Remove credentials file and strip registered environment variables (`--json` supported).

---

### 2.8 `db`
Administrative maintenance operations and storage statistics for the SQLite event persistence store.

```bash
ed-telemetry db {status,prune,vacuum} [options]
```

#### Subcommands
* `status`: Inspect database path, file size on disk, total stored event count, and oldest/newest timestamps (`--json` supported).
* `prune`: Prune historical telemetry events based on age (`--days <N>`) or FIFO total record ceiling (`--max-records <N>`). Prompts for interactive confirmation unless `--force` or `--json` is supplied. Supports optional `--vacuum` to immediately reclaim freed database pages.
* `vacuum`: Execute an explicit SQLite database defragmentation (`VACUUM`) to reclaim unused disk space (`--json` supported).

---

## 3. Exit Codes

| Code | Meaning |
| :--- | :--- |
| `0` | Success / Clean execution or shutdown via `Ctrl+C`. |
| `1` | Configuration or runtime error (e.g., port not wired, missing database). |
| `2` | Command-line parsing error (invalid arguments or flags). |
