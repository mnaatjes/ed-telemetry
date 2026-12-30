---
name: verify-game-process-monitor-on-host
description: Verify GameProcessMonitor against a live ed-telemetry host using scripts/verify_game_process_host.py.
---

# Verify GameProcessMonitor on Host

Follow `docs/how-to/verify_game_process_monitor_on_host.md`:

```bash
export ED_HOST="http://127.0.0.1:8080"
.venv/bin/python scripts/verify_game_process_host.py --url "$ED_HOST" --mode quick
.venv/bin/python scripts/verify_game_process_host.py --url "$ED_HOST" --mode interactive --skip-crash-test
```
