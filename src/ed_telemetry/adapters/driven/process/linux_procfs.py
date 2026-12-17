"""Linux /proc/<pid>/cmdline process probe adapter (zero external dependencies)."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from ....core.domain.game_process import ProcessMatch
from ....core.ports.driven.process_probe_port import ProcessProbePort


class LinuxProcfsProbeAdapter(ProcessProbePort):
    """Stdlib procfs scanner detecting native and Proton/Wine processes via /proc/<pid>/cmdline."""

    def __init__(self, proc_root: Path = Path("/proc")) -> None:
        self._proc_root = proc_root

    def find_process(self, target_names: Iterable[str]) -> ProcessMatch | None:
        """Scan numeric /proc PID directories for any cmdline token ending with a target executable."""
        normalized_targets = {name.strip().lower(): name.strip() for name in target_names if name.strip()}
        if not normalized_targets:
            return None

        try:
            entries = list(self._proc_root.iterdir())
        except OSError:
            return None

        for entry in entries:
            if not entry.name.isdigit():
                continue

            cmdline_path = entry / "cmdline"
            try:
                raw_cmdline = cmdline_path.read_bytes()
            except OSError:
                continue

            if not raw_cmdline:
                continue

            for raw_token in raw_cmdline.split(b"\x00"):
                if not raw_token:
                    continue
                token = raw_token.decode("utf-8", errors="ignore").strip()
                if not token:
                    continue
                # Handle both POSIX ('/') and Windows/Proton ('\\') executable path separators.
                basename = token.replace("\\", "/").rsplit("/", maxsplit=1)[-1].lower()
                if basename in normalized_targets:
                    return ProcessMatch(
                        pid=int(entry.name),
                        process_name=normalized_targets[basename],
                        started_at_utc=None,
                    )

        return None
