from __future__ import annotations

import json
from pathlib import Path

import pytest

import validate_report as vr


def check(text: str, min_findings: int = 0) -> vr.Report:
    report = vr.Report()
    vr.validate_report(text, report, min_findings=min_findings)
    return report


def codes(report: vr.Report) -> set[str]:
    return {issue.code for issue in report.errors}


def warnings(report: vr.Report) -> set[str]:
    return {issue.code for issue in report.warnings}


def mutate(text: str, old: str, new: str) -> str:
    assert old in text, old
    return text.replace(old, new, 1)


def test_valid_fixture_passes_strict(valid_report_text):
    report = check(valid_report_text)
    assert report.ok
    assert report.warnings == []
    assert report.stats["findings"] == 2
    assert report.stats["applied"] == 1
    assert report.stats["important"] == 1
    assert report.stats["suggestion"] == 1


def test_cli_valid_and_json(valid_report_path, capsys):
    assert vr.main([str(valid_report_path), "--strict"]) == 0
    assert "PASS" in capsys.readouterr().out
    assert vr.main([str(valid_report_path), "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["status"] == "pass"
    assert payload["stats"]["findings"] == 2


def test_cli_strict_fails_on_warning(valid_report_text, tmp_path, capsys):
    text = mutate(valid_report_text, "- Limitations: the swap tuning needs a maintenance window and was not applied.\n", "")
    path = tmp_path / "report.md"
    path.write_text(text, encoding="utf-8")
    assert vr.main([str(path), "--strict"]) == 1
    assert vr.main([str(path)]) == 0
    assert "missing-limitations" in capsys.readouterr().err


def test_artifact_marker_errors(valid_report_text):
    report = check(mutate(valid_report_text, "<!-- sysguard:artifact type=report version=1 -->", "no marker"))
    assert "missing-artifact-marker" in codes(report)

    text = mutate(valid_report_text, "type=report version=1", "type=other version=2")
    report = check(text)
    assert "wrong-artifact-type" in codes(report)
    assert "artifact-version" in warnings(report)


def test_metadata_errors(valid_report_text):
    report = check(mutate(valid_report_text, "- Host: web01\n", ""))
    assert "missing-metadata" in codes(report)

    report = check(mutate(valid_report_text, "- Status: Final", "- Status: Approved"))
    assert "approval-status" in codes(report)
    assert "approval-verdict" in codes(report)

    report = check(mutate(valid_report_text, "- Date: 2026-12-02", "- Date: 02/12/2026"))
    assert "invalid-date" in codes(report)

    report = check(mutate(valid_report_text, "- Profile: server", "- Profile: tablet"))
    assert "invalid-profile" in codes(report)

    report = check(mutate(valid_report_text, "- Scope: full", "- Scope: everything"))
    assert "invalid-scope" in codes(report)

    report = check(mutate(valid_report_text, "- Findings: 2", "- Findings: two"))
    assert "invalid-number" in codes(report)

    report = check(mutate(valid_report_text, "- Findings: 2", "- Findings: -1"))
    assert "invalid-number" in codes(report)


def test_section_errors(valid_report_text):
    report = check(mutate(valid_report_text, "<!-- sysguard:section id=summary -->\n", ""))
    assert "missing-section" in codes(report)

    duplicate = mutate(valid_report_text, "<!-- sysguard:section id=environment -->", "<!-- sysguard:section id=summary -->")
    report = check(duplicate)
    assert "duplicate-section" in codes(report)

    unknown = mutate(valid_report_text, "<!-- sysguard:section id=assumptions -->", "<!-- sysguard:section id=extra -->\n<!-- sysguard:section id=assumptions -->")
    report = check(unknown)
    assert "unknown-section" in warnings(report)

    empty = mutate(
        valid_report_text,
        "<!-- sysguard:section id=summary -->\n## Summary\n\nThe host is a FreeBSD server with a healthy ZFS pool and one full dataset.\nTwo findings were raised; the cache cleanup was applied after approval and the\nswap tuning remains open pending a maintenance window.\n\n- Environment reviewed: FreeBSD server\n- Findings: 2\n- Critical findings: 0\n- Important findings: 1\n- Suggestions: 1\n- Actions applied: 1\n",
        "<!-- sysguard:section id=summary -->\n",
    )
    report = check(empty)
    assert "empty-section" in codes(report)
    assert "missing-summary-item" in codes(report)


def test_counts_errors(valid_report_text):
    report = check(mutate(valid_report_text, "<!-- sysguard:counts critical=0 important=1 suggestion=1 -->\n", ""))
    assert "missing-counts" in codes(report)

    report = check(mutate(valid_report_text, "critical=0 important=1 suggestion=1", "critical=x important=1 suggestion=1"))
    assert "invalid-count" in codes(report)

    report = check(mutate(valid_report_text, "critical=0 important=1 suggestion=1", "important=1 suggestion=1"))
    assert "missing-count" in codes(report)

    report = check(mutate(valid_report_text, "important=1 suggestion=1", "important=-1 suggestion=1"))
    assert "invalid-count" in codes(report)

    report = check(mutate(valid_report_text, "critical=0 important=1 suggestion=1", "critical=0 important=2 suggestion=1"))
    assert "counts-mismatch" in codes(report)
    assert "summary-counts-mismatch" in codes(report)


def test_finding_marker_and_order_errors(valid_report_text):
    report = check(mutate(valid_report_text, "<!-- sysguard:finding id=SG-001 area=disk", "<!-- sysguard:finding area=disk"))
    assert "missing-finding-id" in codes(report)

    report = check(mutate(valid_report_text, "<!-- sysguard:finding id=SG-001 area=disk", "<!-- sysguard:finding id=SG-1 area=disk"))
    assert "invalid-finding-id" in codes(report)

    report = check(mutate(valid_report_text, "<!-- sysguard:finding id=SG-002 area=memory", "<!-- sysguard:finding id=SG-001 area=memory"))
    assert "duplicate-finding-id" in codes(report)
    assert "finding-order" in codes(report)

    report = check(mutate(valid_report_text, "<!-- sysguard:finding id=SG-002 area=memory", "<!-- sysguard:finding id=SG-004 area=memory"))
    assert "finding-gap" in warnings(report)


def test_finding_body_errors(valid_report_text):
    report = check(mutate(valid_report_text, "### SG-002: Swap use is higher than the workload baseline\n\n", ""))
    assert "missing-finding-title" in codes(report)

    report = check(mutate(valid_report_text, "<!-- sysguard:finding id=SG-002 area=memory severity=suggestion status=open reversible=true -->", "<!-- sysguard:finding id=SG-002 area=filesystem severity=urgent status=done reversible=maybe -->"))
    assert {"invalid-area", "invalid-severity", "invalid-status", "invalid-reversible"} <= codes(report)

    report = check(mutate(valid_report_text, "- Evidence: `swapinfo -h` shows 38% swap use while `top -b` shows no single runaway process.\n", ""))
    assert "missing-evidence" in codes(report)

    report = check(mutate(valid_report_text, "- Undo command: restore the previous worker count from the backed-up configuration.", "- Undo command: none"))
    assert "missing-undo-command" in codes(report)

    text = mutate(valid_report_text, "severity=suggestion status=open reversible=true", "severity=suggestion status=open reversible=false")
    text = mutate(text, "### SG-002: Swap use is higher than the workload baseline\n\n- Area: memory\n- Severity: suggestion\n- Status: open\n- Reversible: true", "### SG-002: Swap use is higher than the workload baseline\n\n- Area: memory\n- Severity: suggestion\n- Status: open\n- Reversible: false")
    report = check(text)
    assert "irreversible-undo" in warnings(report)
    assert "missing-irreversible-note" in warnings(report)

    report = check(mutate(valid_report_text, "- Backup path: `~/.sysguard/backups/20261202-SG-001-app-cache.tar.gz`", "- Backup path: none"))
    assert "missing-backup" in warnings(report)

    report = check(mutate(valid_report_text, "### SG-002: Swap use is higher than the workload baseline\n\n- Area: memory\n- Severity: suggestion\n- Status: open\n- Reversible: true", "### SG-002: Swap use is higher than the workload baseline\n\n- Area: memory\n- Severity: suggestion\n- Status: open\n- Reversible: false"))
    assert "reversible-mismatch" in warnings(report)


def test_summary_and_metadata_mismatches(valid_report_text):
    text = mutate(valid_report_text, "- Findings: 2\n- Critical findings: 0", "- Findings: 1\n- Critical findings: 0")
    assert "summary-number-mismatch" in codes(check(text))

    text = mutate(valid_report_text, "- Important findings: 1", "- Important findings: 2")
    assert "summary-counts-mismatch" in codes(check(text))

    text = mutate(valid_report_text, "- Suggestions: 1\n- Actions applied: 1", "- Suggestions: 1\n")
    assert "missing-summary-item" in codes(check(text))

    text = mutate(valid_report_text, "- Actions applied: 1\n- Actions reverted: 0", "- Actions applied: 0\n- Actions reverted: 0")
    report = check(text)
    assert "applied-mismatch" in codes(report)
    assert "summary-number-mismatch" in codes(report)

    text = mutate(valid_report_text, "- Actions applied: 1\n- Actions reverted: 0", "- Actions applied: 1\n- Actions reverted: 1")
    assert "reverted-mismatch" in codes(check(text))

    text = mutate(valid_report_text, "- Findings: 2\n- Actions applied", "- Findings: 3\n- Actions applied")
    assert "findings-mismatch" in codes(check(text))


def test_environment_errors(valid_report_text):
    report = check(mutate(valid_report_text, "<!-- sysguard:environment os=freebsd profile=server arch=amd64 -->\n", ""))
    assert "missing-environment-marker" in codes(report)

    report = check(mutate(valid_report_text, "os=freebsd profile=server arch=amd64", "os=plan9 profile=tablet arch=amd64"))
    assert {"invalid-os", "invalid-profile", "os-mismatch"} <= codes(report)

    report = check(mutate(valid_report_text, "os=freebsd profile=server arch=amd64", "os=freebsd profile=desktop arch=amd64"))
    assert "profile-mismatch" in codes(report)

    report = check(mutate(valid_report_text, " arch=amd64", ""))
    assert "missing-arch" in codes(report)

    report = check(mutate(valid_report_text, "- Recovery point: ZFS snapshot `zroot/ROOT/default@sysguard-20261202` before changes.\n", ""))
    assert "missing-recovery-note" in warnings(report)


def test_validation_actions_evidence_traceability(valid_report_text):
    report = check(valid_report_text.replace("- [x]", "- no"))
    assert "missing-validation" in codes(report)

    report = check(mutate(valid_report_text, "- [x] Each change was approved individually.\n", ""))
    assert "missing-validation-consent" in warnings(report)

    report = check(mutate(valid_report_text, "- [x] ZFS snapshot created before the first change.\n", ""))
    assert "missing-validation-recovery" in warnings(report)

    report = check(mutate(valid_report_text, "- [x] The log entry was appended with the correct reversibility flag.\n", ""))
    assert "missing-validation-log" in warnings(report)

    text = mutate(valid_report_text, "- Scope: full", "- Scope: report-only")
    text = mutate(text, "- [x] The log entry was appended with the correct reversibility flag.\n", "")
    report = check(text)
    assert "report-only-applied" in codes(report)
    assert "missing-report-only-log" in warnings(report)

    report = check(mutate(valid_report_text, "| SG-001 | Cache cleanup | applied and verified | `SG-20261202-001` |\n", ""))
    assert "missing-action-row" in codes(report)

    report = check(mutate(valid_report_text, "| SG-001 | Cache cleanup | applied and verified | `SG-20261202-001` |", "| SG-001 | Cache cleanup | applied and verified | none |"))
    assert "missing-log-reference" in codes(report)

    report = check(mutate(valid_report_text, "| SG-001 | Cache cleanup | applied and verified | `SG-20261202-001` |", "| SG-001 | Cache cleanup | applied and verified | SG-20261202-001 |"))
    assert "unformatted-log-reference" in warnings(report)

    report = check(valid_report_text.replace("Command: ", "Ran: "))
    assert "missing-evidence-source" in codes(report)

    report = check(mutate(valid_report_text, "- Limitations: the swap tuning needs a maintenance window and was not applied.\n", ""))
    assert "missing-limitations" in warnings(report)

    report = check(mutate(valid_report_text, "| Finding | Area | Evidence | Verification |", "| Item | Area | Evidence | Verification |"))
    assert "missing-traceability-table" in codes(report)

    report = check(mutate(valid_report_text, "| SG-002 | memory | `swapinfo -h` output | Swap below 10% for 24 hours |\n", ""))
    assert "missing-traceability" in codes(report)

    report = check(mutate(valid_report_text, "| SG-002 | memory | `swapinfo -h` output | Swap below 10% for 24 hours |", "| SG-001 | memory | `swapinfo -h` output | Swap below 10% for 24 hours |"))
    assert "duplicate-traceability" in warnings(report)


def test_questions_approval_placeholders_and_secrets(valid_report_text):
    report = check(mutate(valid_report_text, "### Q-001\n", "### Q-001\n\n### Q-001\n"))
    assert "duplicate-question" in codes(report)

    report = check(mutate(valid_report_text, "- Answer: The owner will confirm during the maintenance window.\n", ""))
    assert "incomplete-question" in codes(report)

    report = check(valid_report_text + "\nLGTM\n")
    assert "approval-language" in warnings(report)

    report = check(valid_report_text + "\nThis is TODO.\n")
    assert "placeholder" in codes(report)

    report = check(valid_report_text + "\nAKIAIOSFODNN7EXAMPLE\n")
    assert "secret" in codes(report)

    report = check(valid_report_text + "\npassword = hunter2\n")
    assert "secret" in codes(report)


def test_min_findings_and_parse_attributes(valid_report_text):
    assert "insufficient-findings" in codes(check(valid_report_text, min_findings=3))
    attributes = vr.parse_attributes('id=SG-001 note="hello world" bare=value')
    assert attributes == {"id": "SG-001", "note": "hello world", "bare": "value"}
    assert vr.metadata_value(valid_report_text, "Host") == "web01"
    assert vr.metadata_value(valid_report_text, "Missing") == ""


def test_scan_helpers_ignore_code_and_comments():
    report = vr.Report()
    vr.scan_placeholders("`TODO`\n\n```\nTODO\n```\n<!-- TODO -->\n", report)
    assert report.errors == []

    report = vr.Report()
    vr.scan_placeholders("TODO\n", report)
    assert codes(report) == {"placeholder"}

    report = vr.Report()
    vr.scan_secrets("Authorization: Bearer [REDACTED]\n", report)
    assert report.errors == []


def test_validate_files_aggregates_and_reports_missing(valid_report_path, tmp_path):
    report = vr.Report()
    vr.validate_files([valid_report_path, valid_report_path], report)
    assert report.ok
    assert report.stats["files"] == 2
    assert report.stats["findings"] == 4

    report = vr.Report()
    vr.validate_files([valid_report_path, tmp_path / "missing.md"], report)
    assert "missing-file" in codes(report)
    assert report.stats["files"] == 2


def test_print_report_text_and_json(valid_report_text):
    report = check(valid_report_text)
    import io
    from contextlib import redirect_stdout, redirect_stderr

    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        vr.print_report(report, False)
    assert "PASS" in out.getvalue()
    assert "2 finding(s)" in out.getvalue()

    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        vr.print_report(report, True)
    payload = json.loads(out.getvalue())
    assert payload["status"] == "pass"

    bad = check(mutate(valid_report_text, "<!-- sysguard:artifact type=report version=1 -->", "none"))
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        vr.print_report(bad, False)
    assert "FAIL" in out.getvalue()
    assert "missing-artifact-marker" in err.getvalue()
