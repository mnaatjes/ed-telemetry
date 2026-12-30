"""Offline unit tests for ed-telemetry MCP server (RFC 0033 / MCP-03, MCP-04, MCP-08)."""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from typing import Any

import pytest

from ed_telemetry.adapters.driving.mcp.server import (
    MAX_FIELD_CHARS,
    MAX_LIMIT,
    create_mcp_server,
)


@dataclass
class _FakeWatcherStatus:
    is_active: bool = True
    state: str = "RUNNING"


@dataclass
class _FakeGameStatus:
    star_system: str = "Sol"
    docked: bool = True


@dataclass
class _FakeEvent:
    id: int
    topic: str
    payload: str


@dataclass
class _FakeLogSnapshot:
    records: list[dict[str, Any]]


class _FakeWatcherPort:
    def get_status(self) -> Any:
        return _FakeWatcherStatus()


class _FakeGamePort:
    def get_game_status(self) -> Any:
        return _FakeGameStatus()


class _FakeFindEventsPort:
    def __init__(self) -> None:
        self.last_limit: int | None = None

    def find_events(self, query: Any) -> tuple[Any, ...]:
        self.last_limit = query.limit
        return (_FakeEvent(id=1, topic="FSDJump", payload="x" * (MAX_FIELD_CHARS + 50)),)


class _FakeLogsPort:
    def get_logs(self, *, min_level: str | None = None, limit: int = 20) -> Any:
        _ = min_level
        return _FakeLogSnapshot(records=[{"level": "INFO", "msg": f"log-{i}"} for i in range(limit)])


def test_mcp_server_tools_and_guards(capsys: pytest.CaptureFixture[str]) -> None:
    """Verify tool discovery, limit clamping, truncation, and zero stdout output."""
    events_port = _FakeFindEventsPort()
    server = create_mcp_server(
        watcher_status_port=_FakeWatcherPort(),  # type: ignore[arg-type]
        game_status_port=_FakeGamePort(),  # type: ignore[arg-type]
        find_events_port=events_port,  # type: ignore[arg-type]
        diagnostic_logs_port=_FakeLogsPort(),  # type: ignore[arg-type]
    )

    tools = asyncio.run(server.list_tools())
    tool_names = {t.name for t in tools}
    assert {"get_watcher_status", "get_game_status", "query_events", "query_logs"} <= tool_names

    events_call = asyncio.run(server.call_tool("query_events", {"limit": 999}))
    assert not events_call.is_error
    events_res = events_call.structured_content or json.loads(events_call.content[0].text)
    assert events_port.last_limit == MAX_LIMIT
    assert events_res["limit"] == MAX_LIMIT
    assert events_res["truncated"] is True

    status_call = asyncio.run(server.call_tool("get_watcher_status", {}))
    status_res = status_call.structured_content or json.loads(status_call.content[0].text)
    assert status_res["status"]["is_active"] is True

    game_call = asyncio.run(server.call_tool("get_game_status", {}))
    game_res = game_call.structured_content or json.loads(game_call.content[0].text)
    assert game_res["game_status"]["star_system"] == "Sol"

    logs_call = asyncio.run(server.call_tool("query_logs", {"limit": 5}))
    logs_res = logs_call.structured_content or json.loads(logs_call.content[0].text)
    assert json.loads(json.dumps(logs_res))["count"] == 5

    # MCP-03: Zero stdout writes during tool execution
    assert capsys.readouterr().out == ""
