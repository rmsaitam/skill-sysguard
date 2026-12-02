#!/usr/bin/env python3
"""Read-only SysGuard environment detection for Windows, macOS, Linux, and FreeBSD."""
from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import sys
from pathlib import Path
from typing import Any, Iterable, Mapping

PLATFORM_NAMES = {
    "windows": "windows",
    "darwin": "macos",
    "macos": "macos",
    "linux": "linux",
    "freebsd": "freebsd",
}

PACKAGE_MANAGERS = {
    "windows": ("winget", "choco", "scoop"),
    "macos": ("brew", "port"),
    "linux": ("apt", "dnf", "pacman", "zypper", "apk"),
    "freebsd": ("pkg",),
}

FIREWALL_TOOLS = {
    "windows": ("netsh",),
    "macos": ("pfctl",),
    "linux": ("ufw", "firewall-cmd", "nft"),
    "freebsd": ("pfctl", "ipfw"),
}

INIT_SYSTEMS = {
    "windows": "windows-service-manager",
    "macos": "launchd",
    "linux": "systemd",
    "freebsd": "rc",
}

KNOWN_TOOLS = (
    "systemctl",
    "launchctl",
    "pkg",
    "pkgctl",
    "apt",
    "dnf",
    "pacman",
    "zypper",
    "apk",
    "brew",
    "port",
    "winget",
    "choco",
    "scoop",
    "pfctl",
    "ipfw",
    "ufw",
    "firewall-cmd",
    "nft",
    "netsh",
    "zfs",
    "zpool",
    "bectl",
    "btrfs",
    "lvs",
    "tmutil",
    "spctl",
    "pmset",
    "powercfg",
    "kldstat",
    "sysrc",
    "service",
    "pkg",
    "drill",
    "dig",
    "ss",
    "sockstat",
    "ip",
    "ifconfig",
    "netstat",
)


def read_text(path: Path, limit: int = 65536) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")[:limit]
    except OSError:
        return ""


def parse_os_release(text: str) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def normalize_platform(system: str) -> str:
    return PLATFORM_NAMES.get(str(system).strip().lower(), "unknown")


def first_available(names: Iterable[str], which: Any) -> str | None:
    for name in names:
        if which(name):
            return name
    return None


def detect_profile(environ: Mapping[str, str], system: str) -> str:
    if environ.get("SSH_CONNECTION") or environ.get("SSH_CLIENT"):
        return "server-signal"
    if environ.get("DISPLAY") or environ.get("WAYLAND_DISPLAY"):
        return "desktop-signal"
    if normalize_platform(system) in {"windows", "macos"}:
        return "desktop-signal"
    return "unknown"


def detect_environment(
    *,
    system: str | None = None,
    release: str | None = None,
    machine: str | None = None,
    node: str | None = None,
    version: str | None = None,
    environ: Mapping[str, str] | None = None,
    which: Any = shutil.which,
    base: Path | None = None,
    euid: int | None = None,
) -> dict[str, Any]:
    base_path = Path("/") if base is None else Path(base)
    environment: Mapping[str, str] = os.environ if environ is None else environ
    raw_system = platform.system() if system is None else system
    os_family = normalize_platform(raw_system)
    os_release = parse_os_release(read_text(base_path / "etc/os-release"))
    if os_family == "linux":
        os_name = os_release.get("PRETTY_NAME") or os_release.get("NAME") or raw_system
    elif os_family == "freebsd":
        os_name = os_release.get("PRETTY_NAME") or "FreeBSD"
    elif os_family == "macos":
        os_name = "macOS"
    elif os_family == "windows":
        os_name = "Windows"
    else:
        os_name = raw_system or "unknown"

    tools = {name: which(name) for name in sorted(set(KNOWN_TOOLS))}
    package_manager = first_available(PACKAGE_MANAGERS.get(os_family, ()), which)
    firewall = first_available(FIREWALL_TOOLS.get(os_family, ()), which)
    init_system = INIT_SYSTEMS.get(os_family, "unknown")

    snapshot = "none"
    if which("zfs") or which("zpool"):
        snapshot = "zfs"
    elif which("bectl"):
        snapshot = "boot-environment"
    elif which("btrfs"):
        snapshot = "btrfs"
    elif which("lvs"):
        snapshot = "lvm"
    elif os_family == "macos" and which("tmutil"):
        snapshot = "apfs-local-snapshot"
    elif os_family == "windows":
        snapshot = "system-restore-or-unknown"

    if euid is not None:
        elevated: bool | str = euid == 0
    elif os_family == "windows":
        elevated = "unknown"
    elif hasattr(os, "geteuid"):
        elevated = os.geteuid() == 0
    else:
        elevated = "unknown"

    return {
        "os": os_family,
        "osName": os_name,
        "osRelease": release if release is not None else platform.release(),
        "kernel": version if version is not None else platform.version(),
        "arch": machine if machine is not None else platform.machine(),
        "hostname": node if node is not None else platform.node(),
        "shell": environment.get("SHELL") or environment.get("COMSPEC") or "unknown",
        "init": init_system,
        "packageManager": package_manager,
        "firewall": firewall,
        "snapshot": snapshot,
        "elevated": elevated,
        "profileHint": detect_profile(environment, raw_system),
        "graphicalSession": bool(environment.get("DISPLAY") or environment.get("WAYLAND_DISPLAY")),
        "sshSession": bool(environment.get("SSH_CONNECTION") or environment.get("SSH_CLIENT")),
        "tools": tools,
        "files": {
            "etc/os-release": (base_path / "etc/os-release").is_file(),
            "etc/rc.conf": (base_path / "etc/rc.conf").is_file(),
            "etc/resolv.conf": (base_path / "etc/resolv.conf").is_file(),
            "usr/local/etc/rc.d": (base_path / "usr/local/etc/rc.d").is_dir(),
            "Library/LaunchAgents": (base_path / "Library/LaunchAgents").is_dir(),
        },
    }


def print_human(data: Mapping[str, Any]) -> None:
    print(f"OS: {data['osName']} ({data['os']})")
    print(f"Kernel: {data['osRelease']} {data['arch']}")
    print(f"Host: {data['hostname']}")
    print(f"Init: {data['init']}")
    print(f"Package manager: {data['packageManager'] or 'unknown'}")
    print(f"Firewall: {data['firewall'] or 'unknown'}")
    print(f"Snapshot: {data['snapshot']}")
    print(f"Elevated: {data['elevated']}")
    print(f"Profile hint: {data['profileHint']}")
    available = [name for name, path in data["tools"].items() if path]
    print(f"Tools: {', '.join(available) if available else 'none detected'}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="Emit JSON (default)")
    parser.add_argument("--human", action="store_true", help="Emit a human-readable summary")
    parser.add_argument(
        "--base",
        default="/",
        help="Root used for standard file probes; useful for tests",
    )
    return parser


def main(argv: Iterable[str] | None = None) -> int:
    args = build_parser().parse_args(list(argv) if argv is not None else None)
    data = detect_environment(base=Path(args.base))
    if args.human:
        print_human(data)
    else:
        print(json.dumps(data, indent=2, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
