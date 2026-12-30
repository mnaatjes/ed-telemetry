---
name: run-cli-daemon
description: Start, inspect, and tail logs for the ed-telemetry daemon CLI.
---

# Run CLI Daemon

See `docs/how-to/run_cli_daemon.md` and `docs/how-to/inspect_logs_and_diagnostics.md`:

```bash
.venv/bin/ed-telemetry serve
.venv/bin/ed-telemetry status
.venv/bin/ed-telemetry status game
.venv/bin/ed-telemetry logs --level WARNING --limit 100
```
