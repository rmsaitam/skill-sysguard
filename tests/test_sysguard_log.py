from __future__ import annotations

import json

import pytest

import sysguard_log as log


def run(state_dir, *args: str) -> int:
    return log.main(["--base-dir", str(state_dir), *args])


def read_log(state_dir, day: str = "2026-12-02") -> list[dict]:
    path = state_dir / "logs" / f"{day}.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def append_reversible(state_dir, entry_id: str | None = None, note: str | None = None) -> int:
    args = [
        "append",
        "--skill",
        "sysguard-disk",
        "--action",
        "delete-cache",
        "--target",
        "https://user:pass@example.com/cache",
        "--backup-path",
        "/tmp/backup.tar",
        "--undo-command",
        "mkdir -p /cache",
        "--reversible",
        "--date",
        "2026-12-02",
        "--ts",
        "2026-12-02T10:00:00Z",
    ]
    if entry_id:
        args.extend(["--id", entry_id])
    if note:
        args.extend(["--note", note])
    return run(state_dir, *args)


def test_init_creates_layout(state_dir, capsys):
    assert run(state_dir, "init") == 0
    assert (state_dir / "logs").is_dir()
    assert (state_dir / "backups").is_dir()
    payload = json.loads(capsys.readouterr().out)
    assert payload["status"] == "ok"
    assert payload["logs"].endswith("logs")


def test_redact_removes_secrets():
    text = "token=abc password: hunter2 Bearer xyz https://user:secret@example.com"
    cleaned = log.redact(text)
    assert "abc" not in cleaned
    assert "hunter2" not in cleaned
    assert "xyz" not in cleaned
    assert "secret" not in cleaned
    assert "[REDACTED]" in cleaned


def test_append_reversible_redacts_and_defaults_id(state_dir, capsys):
    assert append_reversible(state_dir, note="password=hunter2") == 0
    entries = read_log(state_dir)
    assert len(entries) == 1
    entry = entries[0]
    assert entry["id"] == "SG-20261202-001"
    assert entry["target"] == "https://user:[REDACTED]@example.com/cache"
    assert entry["note"] == "password=[REDACTED]"
    assert entry["reversible"] is True
    assert entry["undone"] is False
    assert entry["backup_path"] == "/tmp/backup.tar"
    assert json.loads(capsys.readouterr().out)["status"] == "ok"


def test_append_irreversible_has_no_undo(state_dir):
    code = run(
        state_dir,
        "append",
        "--skill",
        "sysguard-apps",
        "--action",
        "remove",
        "--target",
        "old-app",
        "--irreversible",
        "--date",
        "2026-12-02",
        "--ts",
        "2026-12-02T10:01:00Z",
    )
    assert code == 0
    entry = read_log(state_dir)[0]
    assert entry["reversible"] is False
    assert entry["undo_command"] is None


def test_append_requires_undo_for_reversible(state_dir, capsys):
    code = run(
        state_dir,
        "append",
        "--skill",
        "sysguard-disk",
        "--action",
        "clear",
        "--target",
        "/tmp",
        "--reversible",
        "--date",
        "2026-12-02",
    )
    assert code == log.EXIT_CONFIG
    assert "needs --undo-command" in capsys.readouterr().err


def test_append_rejects_undo_for_irreversible(state_dir, capsys):
    code = run(
        state_dir,
        "append",
        "--skill",
        "sysguard-disk",
        "--action",
        "clear",
        "--target",
        "/tmp",
        "--irreversible",
        "--undo-command",
        "mkdir /tmp",
        "--date",
        "2026-12-02",
    )
    assert code == log.EXIT_CONFIG
    assert "must not provide --undo-command" in capsys.readouterr().err


def test_append_rejects_duplicate_id(state_dir, capsys):
    assert append_reversible(state_dir, "SG-20261202-001") == 0
    capsys.readouterr()
    assert append_reversible(state_dir, "SG-20261202-001") == log.EXIT_CONFIG
    assert "already exists" in capsys.readouterr().err


def test_append_rejects_invalid_id_and_date(state_dir, capsys):
    assert append_reversible(state_dir, "bad-id") == log.EXIT_CONFIG
    assert "must match" in capsys.readouterr().err
    code = run(state_dir, "append", "--skill", "s", "--action", "a", "--target", "t", "--irreversible", "--date", "2026/12/02")
    assert code == log.EXIT_CONFIG
    assert "YYYY-MM-DD" in capsys.readouterr().err


def test_list_and_undo_plan_json(state_dir, capsys):
    assert append_reversible(state_dir) == 0
    assert run(
        state_dir,
        "append",
        "--skill",
        "sysguard-apps",
        "--action",
        "remove",
        "--target",
        "old-app",
        "--irreversible",
        "--date",
        "2026-12-02",
    ) == 0
    capsys.readouterr()

    assert run(state_dir, "list", "--date", "2026-12-02", "--json") == 0
    listed = json.loads(capsys.readouterr().out)
    assert len(listed["entries"]) == 2
    assert listed["problems"] == []

    assert run(state_dir, "undo-plan", "--date", "2026-12-02", "--json") == 0
    plan = json.loads(capsys.readouterr().out)
    assert [entry["id"] for entry in plan["undo_plan"]] == ["SG-20261202-001"]


def test_mark_undone_then_plan_is_empty(state_dir, capsys):
    assert append_reversible(state_dir) == 0
    capsys.readouterr()
    assert run(state_dir, "mark-undone", "--id", "SG-20261202-001", "--date", "2026-12-02", "--note", "rollback") == 0
    marked = json.loads(capsys.readouterr().out)["entry"]
    assert marked["action"] == "undo"
    assert marked["target"] == "SG-20261202-001"
    assert marked["note"] == "rollback"

    assert run(state_dir, "undo-plan", "--date", "2026-12-02", "--json") == 0
    assert json.loads(capsys.readouterr().out)["undo_plan"] == []
    assert run(state_dir, "list", "--date", "2026-12-02", "--json") == 0
    entries = json.loads(capsys.readouterr().out)["entries"]
    assert len(entries) == 1
    assert entries[0]["undone"] is True


def test_mark_undone_rejects_missing_already_done_and_irreversible(state_dir, capsys):
    assert run(state_dir, "mark-undone", "--id", "SG-20261202-999", "--date", "2026-12-02") == log.EXIT_CONFIG
    assert "was not found" in capsys.readouterr().err

    assert append_reversible(state_dir) == 0
    assert run(state_dir, "mark-undone", "--id", "SG-20261202-001", "--date", "2026-12-02") == 0
    capsys.readouterr()
    assert run(state_dir, "mark-undone", "--id", "SG-20261202-001", "--date", "2026-12-02") == log.EXIT_CONFIG
    assert "already marked" in capsys.readouterr().err

    assert run(
        state_dir,
        "append",
        "--skill",
        "sysguard-apps",
        "--action",
        "remove",
        "--target",
        "old-app",
        "--irreversible",
        "--id",
        "SG-20261202-010",
        "--date",
        "2026-12-02",
    ) == 0
    assert run(state_dir, "mark-undone", "--id", "SG-20261202-010", "--date", "2026-12-02") == log.EXIT_CONFIG
    assert "not reversible" in capsys.readouterr().err


def test_list_reports_malformed_lines(state_dir, capsys):
    path = state_dir / "logs" / "2026-12-02.jsonl"
    path.parent.mkdir(parents=True)
    path.write_text('not json\n[1, 2]\n{"id": "SG-20261202-001"}\n', encoding="utf-8")
    assert run(state_dir, "list", "--date", "2026-12-02") == log.EXIT_DATA
    captured = capsys.readouterr()
    assert "invalid JSON" in captured.err
    assert "not a JSON object" in captured.err


def test_read_entries_missing_file_returns_empty(state_dir):
    entries, problems = log.read_entries(state_dir / "logs" / "missing.jsonl")
    assert entries == []
    assert problems == []


def test_validate_entry_rules():
    good = log.make_entry(
        "SG-20261202-001",
        "sysguard-disk",
        "clear",
        "/tmp",
        True,
        "mkdir /tmp",
        None,
        "2026-12-02T10:00:00Z",
    )
    log.validate_entry(good)
    with pytest.raises(log.LogError, match="missing"):
        log.validate_entry({"id": "SG-20261202-001"})
    with pytest.raises(log.LogError, match="must match"):
        log.validate_entry({**good, "id": "nope"})
    with pytest.raises(log.LogError, match="undo_command"):
        log.validate_entry({**good, "undo_command": None})
    with pytest.raises(log.LogError, match="irreversible"):
        log.validate_entry({**good, "reversible": False})
    with pytest.raises(log.LogError, match="true or false"):
        log.validate_entry({**good, "undone": "no"})


def test_next_id_and_undone_ids():
    entries = [
        {"id": "SG-20261202-002", "action": "x"},
        {"id": "SG-20261202-007", "action": "x"},
        {"id": "SG-20261202-bad", "action": "x"},
        {"id": "SG-20261203-001", "action": "x"},
        {"action": "undo", "target": "SG-20261202-002"},
        {"id": "SG-20261202-003", "action": "x", "undone": True, "target": "SG-20261202-003"},
    ]
    assert log.next_id(entries, "2026-12-02") == "SG-20261202-008"
    assert log.undone_ids(entries) == {"SG-20261202-002", "SG-20261202-003"}
    assert log.summarize(entries, set()) == [
        {"id": "SG-20261202-002", "action": "x", "undone": False},
        {"id": "SG-20261202-007", "action": "x", "undone": False},
        {"id": "SG-20261202-bad", "action": "x", "undone": False},
        {"id": "SG-20261203-001", "action": "x", "undone": False},
        {"id": "SG-20261202-003", "action": "x", "undone": False, "target": "SG-20261202-003"},
    ]


def test_log_path_and_print_table(state_dir, capsys):
    with pytest.raises(log.LogError, match="YYYY-MM-DD"):
        log.log_path(state_dir, "today")
    log.print_table([])
    assert "No entries" in capsys.readouterr().out
    log.print_table([{"id": "SG-20261202-001", "skill": "disk", "action": "clear", "reversible": True, "undone": False, "target": "/tmp"}])
    printed = capsys.readouterr().out
    assert "SG-20261202-001" in printed
    assert "/tmp" in printed


def test_main_returns_io_error(monkeypatch, state_dir, capsys):
    def fail(*args, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(log, "append_entry", fail)
    code = run(
        state_dir,
        "append",
        "--skill",
        "sysguard-disk",
        "--action",
        "clear",
        "--target",
        "/tmp",
        "--irreversible",
    )
    assert code == log.EXIT_IO
    assert "I/O error" in capsys.readouterr().err


def test_command_init_and_append_touch_today(state_dir):
    assert run(state_dir, "init") == 0
    today = log.today_iso()
    assert (state_dir / "logs" / f"{today}.jsonl").is_file()
    assert (state_dir / "backups").is_dir()
