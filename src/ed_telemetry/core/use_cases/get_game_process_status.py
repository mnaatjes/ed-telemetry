"""Use case for querying the current game client OS process lifecycle status."""

from __future__ import annotations

from ..ports.driven.process_probe_port import GameProcessStorePort
from ..ports.driving.game_process_port import GameProcessStatusDTO, GetGameProcessStatusPort


class GetGameProcessStatusUseCase(GetGameProcessStatusPort):
    """Stateless interactor translating the latest process snapshot into a boundary DTO."""

    def __init__(self, store: GameProcessStorePort) -> None:
        self._store = store

    def get_game_process_status(self) -> GameProcessStatusDTO:
        """Query the latest monitored game process snapshot as an immutable DTO."""
        snapshot = self._store.get_snapshot()
        return GameProcessStatusDTO(
            state=snapshot.state.value,
            is_running=snapshot.is_running,
            pid=snapshot.pid,
            process_name=snapshot.process_name,
            started_at_utc=snapshot.started_at_utc,
            last_telemetry_at_utc=snapshot.last_telemetry_at_utc,
            exit_reason=snapshot.exit_reason,
        )
