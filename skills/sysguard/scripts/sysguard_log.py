#!/usr/bin/env python3
"""Append-only JSONL audit log for SysGuard with safe undo planning."""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Iterable

DEFAULT_BASE_DIR = Path.home() / ".sysguard"
ID_RE = re.compile(r"^SG-(\d{8})-(\d{3})$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SECRET_PATTERNS = (
    (re.compile(r"(?i)\b(token|password|secret|api[_-]?key)\b\s*[=:]\s*\S+"), r"\1=[REDACTED]"),
    (re.compile(r"(?i)\bBearer\s+\S+"), "Bearer [REDACTED]"),
    (re.compile(r"(?i)(https?://[^/\s:]+:)[^@\s]+@"), r"\1[REDACTED]@"),
)
EXIT_CONFIG = 2
EXIT_DATA = 3
EXIT_IO = 4


class LogError(Exception):
    """Raised when the log request is invalid."""


def today_iso() -> str:
    return date.today().isoformat()


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def redact(value: str) -> str:
    text = str(value)
    for pattern, replacement in SECRET_PATTERNS:
        text = pattern.sub(replacement, text)
    return text


def logs_dir(base_dir: Path) -> Path:
    return base_dir / "logs"


def backups_dir(base_dir: Path) -> Path:
    return base_dir / "backups"


def log_path(base_dir: Path, day: str) -> Path:
    if not DATE_RE.match(day):
        raise LogError(f"Date {day!r} must use YYYY-MM-DD.")
    return logs_dir(base_dir) / f"{day}.jsonl"


def ensure_layout(base_dir: Path) -> dict[str, str]:
    logs = logs_dir(base_dir)
    backups = backups_dir(base_dir)
    logs.mkdir(parents=True, exist_ok=True)
    backups.mkdir(parents=True, exist_ok=True)
    path = log_path(base_dir, today_iso())
    path.touch(exist_ok=True)
    return {"logs": str(logs), "backups": str(backups), "log": str(path)}


def read_entries(path: Path) -> tuple[list[dict[str, Any]], list[str]]:
    entries: list[dict[str, Any]] = []
    problems: list[str] = []
    if not path.exists():
        return entries, problems
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as error:
        raise LogError(f"Cannot read {path}: {error}") from None
    for number, line in enumerate(lines, start=1):
        stripped = line.strip()
        if not stripped:
            continue
        try:
            entry = json.loads(stripped)
        except json.JSONDecodeError:
            problems.append(f"line {number}: invalid JSON")
            continue
        if not isinstance(entry, dict):
            problems.append(f"line {number}: not a JSON object")
            continue
        entries.append(entry)
    return entries, problems


def undone_ids(entries: Iterable[dict[str, Any]]) -> set[str]:
    result: set[str] = set()
    for entry in entries:
        if entry.get("action") == "undo" and entry.get("target"):
            result.add(str(entry["target"]))
        if entry.get("undone") is True and entry.get("action") != "undo" and entry.get("target"):
            result.add(str(entry["target"]))
    return result


def next_id(entries: Iterable[dict[str, Any]], day: str) -> str:
    prefix = f"SG-{day.replace('-', '')}-"
    highest = 0
    for entry in entries:
        value = str(entry.get("id", ""))
        if value.startswith(prefix):
            try:
                highest = max(highest, int(value.rsplit("-", 1)[1]))
            except (ValueError, IndexError):
                continue
    return f"{prefix}{highest + 1:03d}"


def validate_entry(entry: dict[str, Any]) -> None:
    for field in ("id", "ts", "skill", "action", "target", "reversible", "undone"):
        if field not in entry:
            raise LogError(f"Entry is missing {field}.")
    if not ID_RE.match(str(entry["id"])):
        raise LogError("Entry id must match SG-YYYYMMDD-NNN.")
    if not isinstance(entry["reversible"], bool):
        raise LogError("Entry reversible must be true or false.")
    if not isinstance(entry["undone"], bool):
        raise LogError("Entry undone must be true or false.")
    if entry["reversible"] and not entry.get("undo_command"):
        raise LogError("A reversible entry needs an undo_command.")
    if not entry["reversible"] and entry.get("undo_command"):
        raise LogError("An irreversible entry must use undo_command null.")


def append_entry(path: Path, entry: dict[str, Any]) -> None:
    validate_entry(entry)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")
    except OSError as error:
        raise LogError(f"Cannot append to {path}: {error}") from None


def make_entry(
    entry_id: str,
    skill: str,
    action: str,
    target: str,
    reversible: bool,
    undo_command: str | None,
    backup_path: str | None,
    timestamp: str,
    note: str | None = None,
) -> dict[str, Any]:
    entry: dict[str, Any] = {
        "id": redact(entry_id),
        "ts": timestamp,
        "skill": redact(skill),
        "action": redact(action),
        "target": redact(target),
        "backup_path": redact(backup_path) if backup_path else None,
        "undo_command": redact(undo_command) if undo_command else None,
        "reversible": bool(reversible),
        "undone": False,
    }
    if note:
        entry["note"] = redact(note)
    return entry


def summarize(entries: list[dict[str, Any]], undone: set[str]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for entry in entries:
        if entry.get("action") == "undo":
            continue
        view = dict(entry)
        view["undone"] = str(entry.get("id")) in undone
        result.append(view)
    return result


def print_json(payload: Any) -> None:
    print(json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True))


def print_table(entries: list[dict[str, Any]]) -> None:
    if not entries:
        print("No entries.")
        return
    header = f"{'ID':<16} {'SKILL':<20} {'ACTION':<18} {'REVERSIBLE':<10} {'UNDONE':<7} TARGET"
    print(header)
    for entry in entries:
        print(
            f"{str(entry.get('id', '')):<16} "
            f"{str(entry.get('skill', ''))[:20]:<20} "
            f"{str(entry.get('action', ''))[:18]:<18} "
            f"{str(entry.get('reversible', '')).lower():<10} "
            f"{str(entry.get('undone', '')).lower():<7} "
            f"{entry.get('target', '')}"
        )


def command_init(args: argparse.Namespace) -> int:
    layout = ensure_layout(Path(args.base_dir))
    print_json({"status": "ok", **layout})
    return 0


def command_append(args: argparse.Namespace) -> int:
    base_dir = Path(args.base_dir)
    ensure_layout(base_dir)
    day = args.date or today_iso()
    path = log_path(base_dir, day)
    entries, problems = read_entries(path)
    if problems:
        raise LogError(f"{path} has malformed lines: {', '.join(problems)}")
    entry_id = args.id or next_id(entries, day)
    if not ID_RE.match(entry_id):
        raise LogError("Entry id must match SG-YYYYMMDD-NNN.")
    if any(str(entry.get("id")) == entry_id for entry in entries):
        raise LogError(f"Entry id {entry_id} already exists.")
    reversible = args.reversible
    undo_command = None if not reversible else args.undo_command
    if reversible and not undo_command:
        raise LogError("A reversible entry needs --undo-command.")
    if not reversible and args.undo_command:
        raise LogError("An irreversible entry must not provide --undo-command.")
    entry = make_entry(
        entry_id=entry_id,
        skill=args.skill,
        action=args.action,
        target=args.target,
        reversible=reversible,
        undo_command=undo_command,
        backup_path=args.backup_path,
        timestamp=args.ts or now_iso(),
        note=args.note,
    )
    append_entry(path, entry)
    print_json({"status": "ok", "log": str(path), "entry": entry})
    return 0


def command_list(args: argparse.Namespace) -> int:
    base_dir = Path(args.base_dir)
    day = args.date or today_iso()
    path = log_path(base_dir, day)
    entries, problems = read_entries(path)
    undone = undone_ids(entries)
    view = summarize(entries, undone)
    payload = {"log": str(path), "date": day, "entries": view, "problems": problems}
    if args.json:
        print_json(payload)
    else:
        print_table(view)
        for problem in problems:
            print(f"warning: {problem}", file=sys.stderr)
    return EXIT_DATA if problems else 0


def command_undo_plan(args: argparse.Namespace) -> int:
    base_dir = Path(args.base_dir)
    day = args.date or today_iso()
    path = log_path(base_dir, day)
    entries, problems = read_entries(path)
    undone = undone_ids(entries)
    plan = [
        entry
        for entry in summarize(entries, undone)
        if entry.get("reversible") is True and entry.get("undone") is False
    ]
    payload = {"log": str(path), "date": day, "undo_plan": plan, "problems": problems}
    if args.json:
        print_json(payload)
    else:
        print_table(plan)
        for problem in problems:
            print(f"warning: {problem}", file=sys.stderr)
    return EXIT_DATA if problems else 0


def command_mark_undone(args: argparse.Namespace) -> int:
    base_dir = Path(args.base_dir)
    ensure_layout(base_dir)
    day = args.date or today_iso()
    path = log_path(base_dir, day)
    entries, problems = read_entries(path)
    if problems:
        raise LogError(f"{path} has malformed lines: {', '.join(problems)}")
    target = args.id
    original = next((entry for entry in entries if str(entry.get("id")) == target), None)
    if original is None:
        raise LogError(f"Entry {target} was not found in {path}.")
    if original.get("reversible") is not True:
        raise LogError(f"Entry {target} is not reversible and cannot be undone.")
    if target in undone_ids(entries):
        raise LogError(f"Entry {target} is already marked as undone.")
    record = {
        "id": next_id(entries, day),
        "ts": args.ts or now_iso(),
        "skill": "sysguard-undo",
        "action": "undo",
        "target": redact(target),
        "backup_path": None,
        "undo_command": None,
        "reversible": False,
        "undone": True,
    }
    if args.note:
        record["note"] = redact(args.note)
    append_entry(path, record)
    print_json({"status": "ok", "log": str(path), "entry": record})
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--base-dir",
        default=str(DEFAULT_BASE_DIR),
        help="SysGuard state directory; defaults to ~/.sysguard",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    init = subparsers.add_parser("init", help="Create the logs and backups directories")
    init.set_defaults(handler=command_init)

    append = subparsers.add_parser("append", help="Append one action entry")
    append.add_argument("--skill", required=True, help="Area command, such as sysguard-disk")
    append.add_argument("--action", required=True, help="Short action name")
    append.add_argument("--target", required=True, help="Affected file, service, setting, or device")
    append.add_argument("--backup-path", default=None, help="Backup path under ~/.sysguard/backups/")
    append.add_argument("--undo-command", default=None, help="Command that reverses the action")
    group = append.add_mutually_exclusive_group(required=True)
    group.add_argument("--reversible", dest="reversible", action="store_true", help="Action can be undone")
    group.add_argument("--irreversible", dest="reversible", action="store_false", help="Action cannot be undone")
    append.add_argument("--id", default=None, help="Explicit SG-YYYYMMDD-NNN id")
    append.add_argument("--date", default=None, help="Log date in YYYY-MM-DD; defaults to today")
    append.add_argument("--ts", default=None, help="Explicit UTC ISO-8601 timestamp")
    append.add_argument("--note", default=None, help="Optional redacted note")
    append.set_defaults(handler=command_append)

    listing = subparsers.add_parser("list", help="List the day's entries")
    listing.add_argument("--date", default=None, help="Log date in YYYY-MM-DD; defaults to today")
    listing.add_argument("--json", action="store_true", help="Emit JSON")
    listing.set_defaults(handler=command_list)

    undo = subparsers.add_parser("undo-plan", help="List reversible entries that are not undone")
    undo.add_argument("--date", default=None, help="Log date in YYYY-MM-DD; defaults to today")
    undo.add_argument("--json", action="store_true", help="Emit JSON")
    undo.set_defaults(handler=command_undo_plan)

    mark = subparsers.add_parser("mark-undone", help="Append an undo record for one entry")
    mark.add_argument("--id", required=True, help="Original SG-YYYYMMDD-NNN id")
    mark.add_argument("--note", default=None, help="Optional redacted reason")
    mark.add_argument("--date", default=None, help="Log date in YYYY-MM-DD; defaults to today")
    mark.add_argument("--ts", default=None, help="Explicit UTC ISO-8601 timestamp")
    mark.set_defaults(handler=command_mark_undone)
    return parser


def main(argv: Iterable[str] | None = None) -> int:
    args = build_parser().parse_args(list(argv) if argv is not None else None)
    try:
        return int(args.handler(args))
    except LogError as error:
        print(f"sysguard-log: {error}", file=sys.stderr)
        return EXIT_CONFIG
    except OSError as error:
        print(f"sysguard-log: I/O error: {error}", file=sys.stderr)
        return EXIT_IO


if __name__ == "__main__":
    raise SystemExit(main())
