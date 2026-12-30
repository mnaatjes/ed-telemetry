---
title: "Reference: ed-telemetry MCP Server"
tags: ["reference", "diataxis", "ed-telemetry", "mcp"]
created_at: "2026-12-30"
last_updated_at: "2026-12-30"
---

# Reference: `ed-telemetry` MCP Server

`ed-telemetry` exposes a read-only Model Context Protocol (MCP) server over `stdio` wrapping its core driving ports (`RFC 0033`).

## 1. Installation & Launch

```bash
pip install "ed-telemetry[mcp]"
ed-telemetry-mcp
```

## 2. Client Registration (`stdio`)

```json
{
  "mcpServers": {
    "ed-telemetry": {
      "command": "/path/to/.venv/bin/ed-telemetry-mcp",
      "args": []
    }
  }
}
```

## 3. Exposed Tools (`MCP-04` Token Caps)

| Tool | Backing Port | Default / Max Limit |
| :--- | :--- | :--- |
| `get_watcher_status` | `GetWatcherStatusPort` | Single summary object |
| `get_game_status` | `GetLatestGameStatusPort` | Single snapshot |
| `query_events` | `FindTelemetryEventsPort` | `limit = 20` (max `100`, `2000`-char payload cap) |
| `query_logs` | `GetDiagnosticLogsPort` | `limit = 20` (max `100`, `2000`-char message cap) |

## 4. Excluded Capabilities (`MCP-11`)

Mutating lifecycle commands (`serve`, `service`), secret-handling commands (`auth`), destructive database actions (`db vacuum`, `db prune`), and unbounded SSE streams (`stream`, `tail`) are excluded by design (`MCP-06`, `MCP-07`).
