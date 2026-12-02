from __future__ import annotations

import json
from pathlib import Path

import detect_environment as detect


def fake_which(available: set[str]):
    def which(name: str) -> str | None:
        return f"/usr/bin/{name}" if name in available else None

    return which


def make_base(tmp_path: Path, os_release: str | None = None, extra: tuple[str, ...] = ()) -> Path:
    base = tmp_path / "root"
    (base / "etc").mkdir(parents=True)
    if os_release is not None:
        (base / "etc/os-release").write_text(os_release, encoding="utf-8")
    for relative in extra:
        path = base / relative
        if relative.endswith("/"):
            path.mkdir(parents=True, exist_ok=True)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("", encoding="utf-8")
    return base


def test_parse_os_release_and_normalize():
    parsed = detect.parse_os_release('# comment\nNAME="Ubuntu"\nPRETTY_NAME=Ubuntu 24.04\nBAD\nEMPTY=\n')
    assert parsed["NAME"] == "Ubuntu"
    assert parsed["PRETTY_NAME"] == "Ubuntu 24.04"
    assert parsed["EMPTY"] == ""
    assert "BAD" not in parsed
    assert detect.normalize_platform("Linux") == "linux"
    assert detect.normalize_platform("Darwin") == "macos"
    assert detect.normalize_platform("FreeBSD") == "freebsd"
    assert detect.normalize_platform("Windows") == "windows"
    assert detect.normalize_platform("Plan9") == "unknown"


def test_first_available_and_read_text(tmp_path):
    assert detect.first_available(("a", "b"), lambda name: "/bin/" + name if name == "b" else None) == "b"
    assert detect.first_available(("a",), lambda name: None) is None
    assert detect.read_text(tmp_path / "missing") == ""
    path = tmp_path / "value"
    path.write_text("abcdef", encoding="utf-8")
    assert detect.read_text(path, limit=3) == "abc"


def test_detect_profile_signals():
    assert detect.detect_profile({"SSH_CONNECTION": "1"}, "Linux") == "server-signal"
    assert detect.detect_profile({"SSH_CLIENT": "1"}, "Linux") == "server-signal"
    assert detect.detect_profile({"DISPLAY": ":0"}, "Linux") == "desktop-signal"
    assert detect.detect_profile({"WAYLAND_DISPLAY": "wayland-0"}, "Linux") == "desktop-signal"
    assert detect.detect_profile({}, "Darwin") == "desktop-signal"
    assert detect.detect_profile({}, "Windows") == "desktop-signal"
    assert detect.detect_profile({}, "Linux") == "unknown"


def test_linux_detection_with_tools(tmp_path):
    base = make_base(
        tmp_path,
        'PRETTY_NAME="Ubuntu 24.04 LTS"\n',
        ("etc/rc.conf", "etc/resolv.conf", "usr/local/etc/rc.d/", "Library/LaunchAgents/"),
    )
    available = {"systemctl", "apt", "ufw", "zfs", "zpool", "dig"}
    data = detect.detect_environment(
        system="Linux",
        release="6.8.0",
        machine="x86_64",
        node="host1",
        version="#1 SMP",
        environ={"DISPLAY": ":0", "SHELL": "/bin/bash"},
        which=fake_which(available),
        base=base,
        euid=1000,
    )
    assert data["os"] == "linux"
    assert data["osName"] == "Ubuntu 24.04 LTS"
    assert data["osRelease"] == "6.8.0"
    assert data["arch"] == "x86_64"
    assert data["hostname"] == "host1"
    assert data["kernel"] == "#1 SMP"
    assert data["init"] == "systemd"
    assert data["packageManager"] == "apt"
    assert data["firewall"] == "ufw"
    assert data["snapshot"] == "zfs"
    assert data["elevated"] is False
    assert data["profileHint"] == "desktop-signal"
    assert data["graphicalSession"] is True
    assert data["sshSession"] is False
    assert data["tools"]["systemctl"] == "/usr/bin/systemctl"
    assert data["files"]["etc/os-release"] is True
    assert data["files"]["etc/rc.conf"] is True
    assert data["files"]["etc/resolv.conf"] is True
    assert data["files"]["usr/local/etc/rc.d"] is True
    assert data["files"]["Library/LaunchAgents"] is True


def test_freebsd_detection(tmp_path):
    base = make_base(tmp_path, 'PRETTY_NAME="FreeBSD 14.1"\n')
    data = detect.detect_environment(
        system="FreeBSD",
        environ={"SSH_CONNECTION": "1", "SHELL": "/bin/sh"},
        which=fake_which({"zpool", "pkg", "pfctl", "bectl"}),
        base=base,
        euid=0,
    )
    assert data["os"] == "freebsd"
    assert data["osName"] == "FreeBSD 14.1"
    assert data["init"] == "rc"
    assert data["packageManager"] == "pkg"
    assert data["firewall"] == "pfctl"
    assert data["snapshot"] == "zfs"
    assert data["profileHint"] == "server-signal"
    assert data["elevated"] is True
    assert data["sshSession"] is True


def test_macos_and_windows_detection(tmp_path):
    mac = detect.detect_environment(
        system="Darwin",
        environ={},
        which=fake_which({"brew", "pfctl", "tmutil"}),
        base=tmp_path,
        euid=501,
    )
    assert mac["os"] == "macos"
    assert mac["osName"] == "macOS"
    assert mac["init"] == "launchd"
    assert mac["packageManager"] == "brew"
    assert mac["snapshot"] == "apfs-local-snapshot"
    assert mac["profileHint"] == "desktop-signal"

    windows = detect.detect_environment(
        system="Windows",
        environ={"COMSPEC": "cmd.exe"},
        which=fake_which(set()),
        base=tmp_path,
        euid=None,
    )
    assert windows["os"] == "windows"
    assert windows["osName"] == "Windows"
    assert windows["init"] == "windows-service-manager"
    assert windows["snapshot"] == "system-restore-or-unknown"
    assert windows["elevated"] == "unknown"
    assert windows["shell"] == "cmd.exe"


def test_unknown_and_snapshot_variants(tmp_path):
    unknown = detect.detect_environment(
        system="Plan9",
        environ={},
        which=fake_which(set()),
        base=tmp_path,
        euid=1000,
    )
    assert unknown["os"] == "unknown"
    assert unknown["osName"] == "Plan9"
    assert unknown["init"] == "unknown"
    assert unknown["snapshot"] == "none"

    assert detect.detect_environment(system="Linux", which=fake_which({"bectl"}), base=tmp_path, euid=0)["snapshot"] == "boot-environment"
    assert detect.detect_environment(system="Linux", which=fake_which({"btrfs"}), base=tmp_path, euid=0)["snapshot"] == "btrfs"
    assert detect.detect_environment(system="Linux", which=fake_which({"lvs"}), base=tmp_path, euid=0)["snapshot"] == "lvm"


def test_print_human_and_cli(tmp_path, capsys):
    base = make_base(tmp_path, 'PRETTY_NAME="Debian 12"\n')
    data = detect.detect_environment(system="Linux", which=fake_which({"apt"}), base=base, euid=1000)
    detect.print_human(data)
    output = capsys.readouterr().out
    assert "OS: Debian 12 (linux)" in output
    assert "Package manager: apt" in output

    assert detect.main(["--base", str(base), "--human"]) == 0
    assert "OS:" in capsys.readouterr().out

    assert detect.main(["--base", str(base)]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["os"] in {"linux", "windows", "macos", "freebsd", "unknown"}
    assert "tools" in payload
