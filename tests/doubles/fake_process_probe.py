"""In-memory test doubles for OS process probing and game process snapshot storage ports."""

from __future__ import annotations

from collections.abc import Iterable

from ed_telemetry.core.domain.game_process import GameProcessSnapshot, ProcessMatch
from ed_telemetry.core.ports.driven.process_probe_port import GameProcessStorePort, ProcessProbePort


class FakeProcessProbeAdapter(ProcessProbePort):
    """Controllable in-memory ProcessProbePort double for deterministic tests."""

    def __init__(self, match: ProcessMatch | None = None) -> None:
        self.match = match
        self.calls: list[tuple[str, ...]] = []

    def find_process(self, target_names: Iterable[str]) -> ProcessMatch | None:
        targets = tuple(target_names)
        self.calls.append(targets)
        if self.match is None:
            return None
        normalized = {name.lower() for name in targets}
        if self.match.process_name.lower() in normalized:
            return self.match
        return None


class FakeGameProcessStoreAdapter(GameProcessStorePort):
    """Controllable in-memory GameProcessStorePort double for deterministic tests."""

    def __init__(self, snapshot: GameProcessSnapshot | None = None) -> None:
        self.snapshot = snapshot or GameProcessSnapshot.initial()

    def get_snapshot(self) -> GameProcessSnapshot:
        return self.snapshot
