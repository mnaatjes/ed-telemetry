"""Read-only MCP driving adapter for ed-telemetry (RFC 0033 / MCP-01..MCP-11)."""

from __future__ import annotations

import json
import logging
import sys
from dataclasses import asdict, is_dataclass
from typing import Any

from mcp.server import MCPServer

from ed_telemetry.core.ports.driving.telemetry_port import (
    FindTelemetryEventsPort,
    GetDiagnosticLogsPort,
    GetLatestGameStatusPort,
    GetWatcherStatusPort,
    TelemetryQueryDTO,
)

DEFAULT_LIMIT = 20
MAX_LIMIT = 100
MAX_FIELD_CHARS = 2000

CAPABILITY_MANIFEST = {
    "GetWatcherStatusPort": "exposed:get_watcher_status",
    "GetLatestGameStatusPort": "exposed:get_game_status",
    "FindTelemetryEventsPort": "exposed:query_events",
    "GetDiagnosticLogsPort": "exposed:query_logs",
    "GetGameProcessStatusPort": "exposed:get_watcher_status",
    "GetHealthPort": "exposed:get_watcher_status",
    "GetStateHeartbeatPort": "exposed:get_watcher_status",
    "GetTelemetryHeadPort": "exposed:get_watcher_status",
    "GetTelemetryStatePort": "exposed:get_watcher_status",
    "FindJournalPathPort": "excluded:internal_discovery",
    "GetJournalFilesPort": "excluded:internal_discovery",
    "GetAuxiliarySnapshotPort": "excluded:low_level_snapshot",
    "GetDatabaseStatsPort": "excluded:internal_maintenance",
    "GetTelemetryEventsPort": "excluded:unbounded_stream",
    "GetTelemetryStreamPort": "excluded:unbounded_stream",
    "MaintainDatabasePort": "excluded:destructive",
    "ProcessTelemetryStreamPort": "excluded:mutating_lifecycle",
    "SubmitSnapshotRefreshPort": "excluded:mutating_lifecycle",
    "SyncJournalSnapshotPort": "excluded:mutating_lifecycle",
    "cli:auth": "excluded:secret_handling",
    "cli:db": "excluded:destructive",
    "cli:events": "exposed:query_events",
    "cli:logs": "exposed:query_logs",
    "cli:serve": "excluded:mutating_lifecycle",
    "cli:service": "excluded:mutating_lifecycle",
    "cli:status": "exposed:get_watcher_status",
    "cli:stream": "excluded:unbounded_stream",
    "cli:tail": "excluded:unbounded_stream",
    "skill:run-cli-daemon": "excluded:mutating_lifecycle",
    "skill:verify-game-process-monitor-on-host": "excluded:mutating_lifecycle",
}


def _configure_stderr_logging() -> None:
    """Route all MCP adapter logging strictly to stderr (MCP-03)."""
    handler = logging.StreamHandler(sys.stderr)
    logging.getLogger("ed_telemetry.mcp").handlers = [handler]


def _clamp_limit(limit: int) -> int:
    if limit < 1:
        return 1
    return min(limit, MAX_LIMIT)


def _truncate_value(val: Any) -> tuple[Any, bool]:
    if isinstance(val, str) and len(val) > MAX_FIELD_CHARS:
        return val[:MAX_FIELD_CHARS] + "...[truncated]", True
    if is_dataclass(val) and not isinstance(val, type):
        return _truncate_value(asdict(val))
    if isinstance(val, dict):
        truncated = False
        out: dict[str, Any] = {}
        for k, v in val.items():
            tv, was_t = _truncate_value(v)
            out[str(k)] = tv
            truncated = truncated or was_t
        return out, truncated
    if isinstance(val, (list, tuple)):
        truncated = False
        items: list[Any] = []
        for item in val:
            tv, was_t = _truncate_value(item)
            items.append(tv)
            truncated = truncated or was_t
        return items, truncated
    return val, False


def create_mcp_server(
    *,
    watcher_status_port: GetWatcherStatusPort,
    game_status_port: GetLatestGameStatusPort,
    find_events_port: FindTelemetryEventsPort,
    diagnostic_logs_port: GetDiagnosticLogsPort,
) -> MCPServer:
    """Build the MCPServer bound to ed-telemetry driving ports."""
    _configure_stderr_logging()
    mcp = MCPServer("ed-telemetry")

    @mcp.tool()
    def get_watcher_status() -> dict[str, Any]:
        """Get current ed-telemetry watcher health and operational status."""
        status = watcher_status_port.get_status()
        data, truncated = _truncate_value(status)
        return {"status": data, "truncated": truncated}

    @mcp.tool()
    def get_game_status() -> dict[str, Any]:
        """Get the latest Elite Dangerous Status.json cockpit snapshot."""
        snapshot = game_status_port.get_game_status()
        data, truncated = _truncate_value(snapshot)
        return {"game_status": data, "truncated": truncated}

    @mcp.tool()
    def query_events(topic: str | None = None, limit: int = DEFAULT_LIMIT) -> dict[str, Any]:
        """Query persisted telemetry events (bounded to MAX_LIMIT=100)."""
        bounded = _clamp_limit(limit)
        records = find_events_port.find_events(TelemetryQueryDTO(topic=topic, limit=bounded))
        items, truncated = _truncate_value(list(records))
        return {"count": len(items), "limit": bounded, "events": items, "truncated": truncated}

    @mcp.tool()
    def query_logs(level: str | None = None, limit: int = DEFAULT_LIMIT) -> dict[str, Any]:
        """Query recent diagnostic logs (bounded to MAX_LIMIT=100)."""
        bounded = _clamp_limit(limit)
        snapshot = diagnostic_logs_port.get_logs(min_level=level, limit=bounded)
        data, truncated = _truncate_value(snapshot)
        if isinstance(data, dict) and "records" in data:
            records = data["records"][:bounded]
            return {
                "count": len(records),
                "limit": bounded,
                "records": records,
                "truncated": truncated,
            }
        return {"limit": bounded, "logs": json.loads(json.dumps(data, default=str)), "truncated": truncated}

    return mcp
