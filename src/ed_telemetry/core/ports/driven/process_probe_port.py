"""Driven (outbound / secondary) port contracts for OS process probing and state storage."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Protocol, runtime_checkable

from ...domain.game_process import GameProcessSnapshot, ProcessMatch
from ..base import DrivenPort


@runtime_checkable
class ProcessProbePort(DrivenPort, Protocol):
    """Driven port contract for detecting whether a target OS process is running."""

    def find_process(self, target_names: Iterable[str]) -> ProcessMatch | None: ...


@runtime_checkable
class GameProcessStorePort(DrivenPort, Protocol):
    """Driven port contract for reading the latest monitored game process snapshot."""

    def get_snapshot(self) -> GameProcessSnapshot: ...


__all__ = (
    "GameProcessStorePort",
    "ProcessProbePort",
)
