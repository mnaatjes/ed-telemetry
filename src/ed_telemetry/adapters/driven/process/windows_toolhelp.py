"""Windows Win32 Toolhelp32 process probe adapter using stdlib ctypes (zero external dependencies)."""

from __future__ import annotations

import ctypes
import sys
from collections.abc import Iterable
from typing import Any

from ....core.domain.game_process import ProcessMatch
from ....core.ports.driven.process_probe_port import ProcessProbePort

TH32CS_SNAPPROCESS = 0x00000002
INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
MAX_PATH = 260


class _PROCESSENTRY32W(ctypes.Structure):
    """Win32 PROCESSENTRY32W structure for CreateToolhelp32Snapshot process enumeration."""

    _fields_ = [
        ("dwSize", ctypes.c_uint32),
        ("cntUsage", ctypes.c_uint32),
        ("th32ProcessID", ctypes.c_uint32),
        ("th32DefaultHeapID", ctypes.c_size_t),
        ("th32ModuleID", ctypes.c_uint32),
        ("cntThreads", ctypes.c_uint32),
        ("th32ParentProcessID", ctypes.c_uint32),
        ("pcPriClassBase", ctypes.c_long),
        ("dwFlags", ctypes.c_uint32),
        ("szExeFile", ctypes.c_wchar * MAX_PATH),
    ]


class WindowsProcessProbeAdapter(ProcessProbePort):
    """Stdlib ctypes kernel32 scanner enumerating Windows processes without spawning subprocesses."""

    def find_process(self, target_names: Iterable[str]) -> ProcessMatch | None:
        """Enumerate running Windows processes via CreateToolhelp32Snapshot."""
        if sys.platform != "win32":
            return None

        normalized_targets = {name.strip().lower(): name.strip() for name in target_names if name.strip()}
        if not normalized_targets:
            return None

        windll: Any = getattr(ctypes, "windll", None)
        if windll is None:
            return None

        kernel32 = windll.kernel32
        snapshot_handle = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
        if not snapshot_handle or snapshot_handle == INVALID_HANDLE_VALUE:
            return None

        try:
            entry = _PROCESSENTRY32W()
            entry.dwSize = ctypes.sizeof(_PROCESSENTRY32W)

            has_entry = bool(kernel32.Process32FirstW(snapshot_handle, ctypes.byref(entry)))
            while has_entry:
                exe_name = str(entry.szExeFile).strip()
                exe_lower = exe_name.lower()
                if exe_lower in normalized_targets and int(entry.th32ProcessID) > 0:
                    return ProcessMatch(
                        pid=int(entry.th32ProcessID),
                        process_name=normalized_targets[exe_lower],
                        started_at_utc=None,
                    )
                has_entry = bool(kernel32.Process32NextW(snapshot_handle, ctypes.byref(entry)))
        finally:
            kernel32.CloseHandle(snapshot_handle)

        return None
