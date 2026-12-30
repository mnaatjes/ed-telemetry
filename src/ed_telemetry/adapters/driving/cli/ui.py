"""Pure-stdlib CLI presentation primitives for ed-telemetry (RFC 0031 / ADR 0024)."""

from __future__ import annotations

import os
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Literal, TextIO

WORKBENCH_THEME: dict[str, str] = {
    "ok": "bold green",
    "pass": "bold green",
    "warn": "yellow",
    "err": "bold red",
    "info": "cyan",
    "accent": "cyan",
    "muted": "dim",
    "ts": "dim",
    "label": "bold white",
}

_ANSI: dict[str, str] = {
    "ok": "\033[1;32m",
    "warn": "\033[33m",
    "err": "\033[1;31m",
    "info": "\033[36m",
    "dim": "\033[2m",
    "reset": "\033[0m",
}

STATUS_TOKENS: dict[str, str] = {
    "ok": "[OK]",
    "warn": "[WARN]",
    "err": "[ERR]",
    "info": "[INFO]",
}


class OutputMode(StrEnum):
    """Supported CLI output modes."""

    RICH = "rich"
    PLAIN = "plain"
    JSON = "json"
    QUIET = "quiet"


def resolve_output_mode(
    *,
    json_flag: bool = False,
    plain_flag: bool = False,
    quiet_flag: bool = False,
) -> OutputMode:
    """Resolve mutually exclusive output mode flags with deterministic precedence."""
    if json_flag:
        return OutputMode.JSON
    if plain_flag:
        return OutputMode.PLAIN
    if quiet_flag:
        return OutputMode.QUIET
    return OutputMode.RICH


@dataclass
class StdlibConsole:
    """Minimal stdlib console honoring NO_COLOR, TERM=dumb, --no-color, and TTY state."""

    use_color: bool
    stream: TextIO

    def print(self, text: str = "") -> None:
        self.stream.write(f"{text}\n")
        self.stream.flush()

    def print_exception(self) -> None:
        import traceback

        traceback.print_exc(file=self.stream)


def create_console(
    *,
    no_color: bool = False,
    stderr: bool = False,
    file: TextIO | None = None,
) -> StdlibConsole:
    """Create a stdlib console honoring NO_COLOR, TERM=dumb, --no-color, and TTY state."""
    stream = file if file is not None else (sys.stderr if stderr else sys.stdout)
    term_dumb = os.environ.get("TERM", "").lower() == "dumb"
    no_color_env = os.environ.get("NO_COLOR", "") != ""
    is_tty = hasattr(stream, "isatty") and stream.isatty()
    use_color = is_tty and not no_color and not term_dumb and not no_color_env
    return StdlibConsole(use_color=use_color, stream=stream)


def kv_table(rows: Sequence[tuple[str, str]], *, title: str | None = None) -> str:
    """Build a borderless key-value table (box=None equivalent) for clean SSH copy-paste."""
    lines: list[str] = []
    if title:
        lines.append(title)
    width = max((len(k) for k, _ in rows), default=0)
    for key, value in rows:
        lines.append(f"{key.ljust(width)}  {value}")
    return "\n".join(lines)


def section_rule(title: str) -> str:
    """Build a semantic section divider (Rule equivalent)."""
    return f"--- {title} ---"


def status_badge(level: Literal["ok", "warn", "err", "info"], text: str) -> str:
    """Format an ASCII status token."""
    token = STATUS_TOKENS[level]
    return f"{token} {text}"


def create_progress(*, enabled: bool) -> dict[str, bool]:
    """Return progress configuration honoring TTY/plain/json gating (disable/transient)."""
    return {"disable": not enabled, "transient": True}
