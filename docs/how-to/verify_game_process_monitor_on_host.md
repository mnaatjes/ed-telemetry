---
title: "How to Verify GameProcessMonitor on a Live Host"
tags: ["how-to", "verification", "game-process", "api", "sse", "host-testing"]
created_at: "2026-12-17"
last_updated_at: "2026-12-17"
---

# How to Verify GameProcessMonitor on a Live Host

This guide walks through verifying that `GameProcessMonitor` in `ed-telemetry` accurately detects `EliteDangerous64.exe` (both native Windows and Linux/Steam Proton), classifies clean exits versus crashes/force-kills, and emits transition-only Server-Sent Events (SSE) on a live gameplay host such as `michael-desktop`.

You can run this verification immediately after upgrading `ed-telemetry` — no client libraries (`ed-client-core`, `ed-event-client`, `ed-state-client`) are required.

---

## 1. Prerequisites

1. `ed-telemetry` (`v1.2.0` or later) is running on the gameplay host (default `http://127.0.0.1:8080`).
2. Your API key is exported in your shell:

```bash
export ED_API_KEY="your-api-key-here"
export ED_HOST="http://127.0.0.1:8080"
```

---

## 2. Automated Verification Script (Recommended)

`ed-telemetry` includes a zero-dependency Python verification script ([`scripts/verify_game_process_host.py`](../../scripts/verify_game_process_host.py)) that tests both `GET /api/v1/system/game-process` and `GET /api/v1/events/stream` (`telemetry.lifecycle`) at the same time.

### 2.1 Quick Post-Upgrade Smoke Check (Non-Interactive, ~2 seconds)

Verify authentication, response headers, JSON schema, and SSE handshake without launching the game:

```bash
python3 scripts/verify_game_process_host.py --url "$ED_HOST" --mode quick
```

### 2.2 Full 5-Stage Interactive Host Verification

Verify launch detection, steady-state silence, clean shutdown, and force-kill detection with real gameplay:

```bash
python3 scripts/verify_game_process_host.py --url "$ED_HOST" --mode interactive
```

To skip the force-kill test (Stage 5), pass `--skip-crash-test`:

```bash
python3 scripts/verify_game_process_host.py --url "$ED_HOST" --mode interactive --skip-crash-test
```

---

## 3. Manual Verification with `curl`

If you prefer to inspect raw HTTP and SSE responses directly without the script, use two terminals.

### Terminal 1: Watch Live `telemetry.lifecycle` SSE Events

```bash
curl -N -s -H "Authorization: Bearer $ED_API_KEY" \
  "$ED_HOST/api/v1/events/stream" | grep --line-buffered -E "connected|telemetry\.lifecycle"
```

You should immediately see:

```text
data: {"event":"connected"}
```

### Terminal 2: Step Through All 5 Stages

1. **Stage 1 — Verify Auth & Stopped State** (with Elite Dangerous closed):

   ```bash
   # Expect HTTP 401 Unauthorized
   curl -i "$ED_HOST/api/v1/system/game-process"

   # Expect HTTP 200 OK with "state": "STOPPED" and "is_running": false
   curl -i -H "Authorization: Bearer $ED_API_KEY" "$ED_HOST/api/v1/system/game-process"
   ```

   Confirm response headers include:
   - `X-Telemetry-Source: process-monitor`
   - `X-Telemetry-Plane: system`

2. **Stage 2 — Launch Elite Dangerous**:
   - Start Elite Dangerous from Steam/Launcher.
   - Within 3–6 seconds, Terminal 1 should print **one** `telemetry.lifecycle` event containing `"event": "GameProcessStateChanged"` and `"state": "RUNNING_ACTIVE"`.
   - Re-run the authenticated `curl` in Terminal 2 and confirm `"is_running": true`, a positive `"pid"`, and `"process_name": "EliteDangerous64.exe"`.

3. **Stage 3 — Confirm Zero Steady-State Spam**:
   - Leave the game running for 12+ seconds (4 poll cycles).
   - Confirm Terminal 1 prints **zero** additional `telemetry.lifecycle` lines.

4. **Stage 4 — Clean Shutdown**:
   - Exit the game normally via **Exit to Desktop** (so the game writes a `Shutdown` journal event).
   - Within 3–6 seconds, Terminal 1 should print **one** `telemetry.lifecycle` event with `"state": "STOPPED_CLEAN"` and `"exit_reason": "clean_shutdown"`.
   - Confirm `GET /api/v1/system/game-process` returns `"state": "STOPPED_CLEAN"` and `"is_running": false`.

5. **Stage 5 — Crash / Force-Kill Detection**:
   - Relaunch Elite Dangerous and confirm `"state": "RUNNING_ACTIVE"` (note the returned `"pid"`).
   - Force-terminate the process without exiting cleanly:
     - **Linux / Proton:** `kill -9 <pid>`
     - **Windows:** End Task on `EliteDangerous64.exe` in Task Manager
   - Within 3–6 seconds, Terminal 1 should print **one** `telemetry.lifecycle` event with `"state": "STOPPED_CRASH_OR_KILL"` and `"exit_reason": "crash_or_force_kill"`.

---

## 4. Troubleshooting

| Symptom | Likely Cause | Fix |
| :--- | :--- | :--- |
| `401 Unauthorized` on authenticated request | `ED_API_KEY` mismatch with daemon credentials file | Check `~/.config/ed-telemetry/credentials.json` or `ED_API_KEY` env var on the daemon |
| `503 Service Unavailable` | Daemon started with custom `HttpApiAdapter` without `game_process_status_port` | Ensure daemon is launched via `ed-telemetry` CLI (`bootstrap/container.py`) |
| Stays `STOPPED` after launching on Linux/Proton | Executable name differs or `/proc/<pid>/cmdline` unreadable | Inspect `ps aux \| grep -i elitedangerous` to verify exact executable basename |
| Clean exit classified as `STOPPED_CRASH_OR_KILL` | Journal watcher was stopped or did not ingest `Shutdown` event before process exited | Confirm `GET /api/v1/system/watcher` shows `"is_active": true` and active journal is tracked |
