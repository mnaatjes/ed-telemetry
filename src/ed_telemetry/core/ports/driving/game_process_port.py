"""Driving (inbound / primary) port contract for querying game process lifecycle status."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from ..base import DrivingPort
from ..dto.telemetry_dto import GameProcessStatusDTO


@runtime_checkable
class GetGameProcessStatusPort(DrivingPort, Protocol):
    """Primary driving port for inspecting monitored game client process status."""

    def get_game_process_status(self) -> GameProcessStatusDTO: ...


__all__ = (
    "GameProcessStatusDTO",
    "GetGameProcessStatusPort",
)
