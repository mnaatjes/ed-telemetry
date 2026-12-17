"""Unit tests for LinuxProcfsProbeAdapter using a simulated /proc tree."""

from __future__ import annotations

from pathlib import Path

from ed_telemetry.adapters.driven.process.linux_procfs import LinuxProcfsProbeAdapter


def test_linux_procfs_probe_detects_proton_wine_cmdline(tmp_path: Path) -> None:
    """LinuxProcfsProbeAdapter matches EliteDangerous64.exe inside Proton cmdline."""
    # Non-numeric entries should be ignored
    (tmp_path / "self").mkdir()
    (tmp_path / "cpuinfo").write_text("processor: 0\n", encoding="utf-8")

    # Unrelated process
    other_pid = tmp_path / "101"
    other_pid.mkdir()
    (other_pid / "cmdline").write_bytes(b"/usr/bin/python3\x00server.py\x00")

    # Proton / Wine Elite Dangerous process (Windows backslash path)
    ed_pid = tmp_path / "54321"
    ed_pid.mkdir()
    proton_cmdline = (
        b"Z:\\home\\pilot\\.local\\share\\Steam\\steamapps\\common\\Elite Dangerous\\"
        b"Products\\elite-dangerous-odyssey-64\\EliteDangerous64.exe\x00/novr\x00"
    )
    (ed_pid / "cmdline").write_bytes(proton_cmdline)

    probe = LinuxProcfsProbeAdapter(proc_root=tmp_path)
    match = probe.find_process(("EliteDangerous64.exe",))

    assert match is not None
    assert match.pid == 54321
    assert match.process_name == "EliteDangerous64.exe"


def test_linux_procfs_probe_handles_missing_cmdline_and_no_match(tmp_path: Path) -> None:
    """Vanished PID directory without cmdline file is skipped gracefully."""
    vanished = tmp_path / "99999"
    vanished.mkdir()
    # Intentionally no cmdline file inside 99999/

    probe = LinuxProcfsProbeAdapter(proc_root=tmp_path)
    assert probe.find_process(("EliteDangerous64.exe",)) is None


def test_linux_procfs_probe_handles_nonexistent_proc_root(tmp_path: Path) -> None:
    """Nonexistent proc_root returns None without raising."""
    probe = LinuxProcfsProbeAdapter(proc_root=tmp_path / "does_not_exist")
    assert probe.find_process(("EliteDangerous64.exe",)) is None
