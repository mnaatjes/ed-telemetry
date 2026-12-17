"""Zero-dependency OS process probe and lifecycle monitor adapters."""

from __future__ import annotations

from .linux_procfs import LinuxProcfsProbeAdapter
from .monitor import DEFAULT_TARGET_PROCESS_NAMES, GameProcessMonitorThread
from .windows_toolhelp import WindowsProcessProbeAdapter

__all__ = (
    "DEFAULT_TARGET_PROCESS_NAMES",
    "GameProcessMonitorThread",
    "LinuxProcfsProbeAdapter",
    "WindowsProcessProbeAdapter",
)
