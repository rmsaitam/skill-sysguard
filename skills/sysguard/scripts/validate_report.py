#!/usr/bin/env python3
"""Validate a SysGuard Markdown report against the report contract."""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

ARTIFACT_MARKER_RE = re.compile(r"<!--\s*sysguard:artifact\s+([^>]*?)-->")
SECTION_MARKER_RE = re.compile(r"<!--\s*sysguard:section\s+([^>]*?)-->")
FINDING_MARKER_RE = re.compile(r"<!--\s*sysguard:finding\s+([^>]*?)-->")
COUNTS_MARKER_RE = re.compile(r"<!--\s*sysguard:counts\s+([^>]*?)-->")
ENV_MARKER_RE = re.compile(r"<!--\s*sysguard:environment\s+([^>]*?)-->")
ATTRIBUTE_RE = re.compile(r"([A-Za-z_][A-Za-z0-9_-]*)=(\"[^\"]*\"|'[^']*'|[^\s]+)")
FINDING_ID_RE = re.compile(r"^SG-(\d{3})$")
QUESTION_RE = re.compile(r"(?m)^###\s+Q-(\d{3})\s*$")
CHECKBOX_RE = re.compile(r"(?m)^\s*-\s*\[[ xX]\]")
TITLE_RE = re.compile(r"(?m)^#{2,4}\s+(.+?)\s*$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
LOG_ID_RE = re.compile(r"SG-\d{8}-\d{3}")
PLACEHOLDER_RE = re.compile(
    r"\b(?:TODO|TBD|FIXME)\b|\[insert\b|<insert\b|\[placeholder\b|<placeholder\b|lorem ipsum",
    re.IGNORECASE,
)
SECRET_PATTERNS = (
    ("AWS access key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("GitHub token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b")),
    ("GitHub fine-grained token", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b")),
    ("private key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----")),
    ("Slack token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("JSON Web Token", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("Bearer header", re.compile(r"Authorization:\s*Bearer\s+(?!\[REDACTED\])\S+", re.IGNORECASE)),
    ("password assignment", re.compile(r"(?i)\bpassword\s*[=:]\s*(?!\[REDACTED\])\S+")),
)
FIELD_PATTERNS = {
    "area": re.compile(r"(?mi)^\s*-\s*Area:\s*(.+?)\s*$"),
    "severity": re.compile(r"(?mi)^\s*-\s*Severity:\s*(.+?)\s*$"),
    "status": re.compile(r"(?mi)^\s*-\s*Status:\s*(.+?)\s*$"),
    "reversible": re.compile(r"(?mi)^\s*-\s*Reversible:\s*(.+?)\s*$"),
    "evidence": re.compile(r"(?mi)^\s*-\s*Evidence:\s*(.+?)\s*$"),
    "impact": re.compile(r"(?mi)^\s*-\s*Impact:\s*(.+?)\s*$"),
    "proposed action": re.compile(r"(?mi)^\s*-\s*Proposed action:\s*(.+?)\s*$"),
    "undo command": re.compile(r"(?mi)^\s*-\s*Undo command:\s*(.+?)\s*$"),
    "backup path": re.compile(r"(?mi)^\s*-\s*Backup path:\s*(.+?)\s*$"),
    "verification": re.compile(r"(?mi)^\s*-\s*Verification:\s*(.+?)\s*$"),
}
FIELD_MIN_LENGTHS = {
    "area": 2,
    "severity": 4,
    "status": 3,
    "reversible": 2,
    "evidence": 10,
    "impact": 10,
    "proposed action": 10,
    "undo command": 2,
    "backup path": 2,
    "verification": 10,
}
REQUIRED_SECTIONS = (
    "summary",
    "environment",
    "findings",
    "actions",
    "validation",
    "evidence",
    "assumptions",
    "traceability",
)
MIN_CONTENT_LINES = {
    "summary": 4,
    "environment": 2,
    "findings": 2,
    "actions": 1,
    "validation": 1,
    "evidence": 2,
    "assumptions": 1,
    "traceability": 2,
}
METADATA_FIELDS = (
    "Status",
    "Date",
    "Host",
    "OS",
    "Profile",
    "Scope",
    "Findings",
    "Actions applied",
    "Actions reverted",
    "Review language",
)
ALLOWED_SEVERITIES = ("critical", "important", "suggestion")
ALLOWED_STATUSES = ("open", "applied", "skipped", "failed", "reverted", "needs-validation")
ALLOWED_AREAS = ("disk", "memory", "initialize", "power", "apps", "driver", "printer", "network", "security", "backup")
ALLOWED_PROFILES = ("server", "desktop")
ALLOWED_SCOPES = ("full", "report-only", "area", "audit", "undo")
ALLOWED_OS = ("windows", "macos", "linux", "freebsd")
ALLOWED_REPORT_STATUSES = ("draft", "final", "superseded")
NONE_VALUES = {"none", "n/a", "na", "-", ""}
SEVERITY_LABELS = {"critical": "critical", "important": "important", "suggestion": "suggestion"}


@dataclass
class Issue:
    level: str
    code: str
    message: str
    location: str = ""


@dataclass
class Report:
    errors: list[Issue] = field(default_factory=list)
    warnings: list[Issue] = field(default_factory=list)
    stats: dict[str, object] = field(default_factory=dict)

    def error(self, code: str, message: str, location: str = "") -> None:
        self.errors.append(Issue("error", code, message, location))

    def warning(self, code: str, message: str, location: str = "") -> None:
        self.warnings.append(Issue("warning", code, message, location))

    @property
    def ok(self) -> bool:
        return not self.errors

    def to_dict(self) -> dict[str, object]:
        return {
            "status": "pass" if self.ok else "fail",
            "stats": self.stats,
            "errors": [issue.__dict__ for issue in self.errors],
            "warnings": [issue.__dict__ for issue in self.warnings],
        }


@dataclass
class Finding:
    finding_id: str
    attributes: dict[str, str]
    body: str
    title: str
    fields: dict[str, str]
    section_id: str

    @property
    def status(self) -> str:
        return self.attributes.get("status", "").strip().lower()

    @property
    def severity(self) -> str:
        return self.attributes.get("severity", "").strip().lower()

    @property
    def reversible(self) -> str:
        return self.attributes.get("reversible", "").strip().lower()


def parse_attributes(raw: str) -> dict[str, str]:
    attributes: dict[str, str] = {}
    for match in ATTRIBUTE_RE.finditer(raw):
        key = match.group(1).lower()
        value = match.group(2)
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
            value = value[1:-1]
        attributes[key] = value.strip()
    return attributes


def marker_positions(text: str, pattern: re.Pattern[str]) -> list[tuple[int, int, dict[str, str]]]:
    return [(match.start(), match.end(), parse_attributes(match.group(1))) for match in pattern.finditer(text)]


def section_bodies(text: str) -> dict[str, str]:
    markers = marker_positions(text, SECTION_MARKER_RE)
    bodies: dict[str, str] = {}
    for index, (_, end, attributes) in enumerate(markers):
        section_id = attributes.get("id", "")
        next_start = markers[index + 1][0] if index + 1 < len(markers) else len(text)
        bodies[section_id] = text[end:next_start]
    return bodies


def nonempty_content_lines(text: str) -> list[str]:
    lines: list[str] = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or re.fullmatch(r"<!--.*?-->", line) or line.startswith("#"):
            continue
        lines.append(line)
    return lines


def metadata_value(text: str, label: str) -> str:
    match = re.search(rf"(?mi)^\s*-\s*{re.escape(label)}:\s*(.+?)\s*$", text)
    return match.group(1).strip() if match else ""


def parse_metadata(text: str) -> dict[str, str]:
    return {label: metadata_value(text, label) for label in METADATA_FIELDS}


def parse_findings(text: str) -> list[Finding]:
    finding_markers = marker_positions(text, FINDING_MARKER_RE)
    section_markers = marker_positions(text, SECTION_MARKER_RE)
    boundaries: list[tuple[int, str, dict[str, str]]] = []
    for position, _, attributes in section_markers:
        boundaries.append((position, "section", attributes))
    for position, _, attributes in finding_markers:
        boundaries.append((position, "finding", attributes))
    boundaries.sort(key=lambda entry: entry[0])

    findings: list[Finding] = []
    for start, end, attributes in finding_markers:
        next_positions = [position for position, _, _ in boundaries if position >= end]
        next_start = min(next_positions) if next_positions else len(text)
        body = text[end:next_start]
        title_match = TITLE_RE.search(body)
        fields: dict[str, str] = {}
        for name, pattern in FIELD_PATTERNS.items():
            match = pattern.search(body)
            fields[name] = match.group(1).strip() if match else ""
        section_id = ""
        for position, kind, section_attributes in boundaries:
            if kind == "section" and position < start:
                section_id = section_attributes.get("id", "")
        findings.append(
            Finding(
                finding_id=attributes.get("id", ""),
                attributes=attributes,
                body=body,
                title=title_match.group(1).strip() if title_match else "",
                fields=fields,
                section_id=section_id,
            )
        )
    return findings


def parse_counts(text: str, report: Report) -> dict[str, int] | None:
    marker = COUNTS_MARKER_RE.search(text)
    if not marker:
        report.error("missing-counts", "The report is missing the sysguard:counts marker.")
        return None
    attributes = parse_attributes(marker.group(1))
    counts: dict[str, int] = {}
    for severity in ALLOWED_SEVERITIES:
        raw = attributes.get(severity)
        if raw is None:
            report.error("missing-count", f"Counts marker is missing {severity}.")
            continue
        try:
            value = int(raw)
        except ValueError:
            report.error("invalid-count", f"Counts marker has a non-integer {severity} value: {raw}.")
            continue
        if value < 0:
            report.error("invalid-count", f"Counts marker has a negative {severity} value.")
            continue
        counts[severity] = value
    return counts


def parse_questions(text: str, report: Report) -> list[tuple[str, str]]:
    matches = list(QUESTION_RE.finditer(text))
    questions: list[tuple[str, str]] = []
    seen: set[str] = set()
    for index, match in enumerate(matches):
        question_id = f"Q-{match.group(1)}"
        if question_id in seen:
            report.error("duplicate-question", f"Open question {question_id} is defined more than once.")
        seen.add(question_id)
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        block = text[match.end() : end]
        question_match = re.search(r"(?mi)^\s*-\s*Question:\s*(.+?)\s*$", block)
        answer_match = re.search(r"(?mi)^\s*-\s*Answer:\s*(.+?)\s*$", block)
        question = question_match.group(1).strip() if question_match else ""
        answer = answer_match.group(1).strip() if answer_match else ""
        if question and answer:
            questions.append((question, answer))
        else:
            report.error("incomplete-question", f"Open question {question_id} needs a Question and an Answer line.")
    return questions


def validate_metadata(metadata: dict[str, str], report: Report) -> dict[str, object]:
    parsed: dict[str, object] = {}
    for label in METADATA_FIELDS:
        if not metadata.get(label):
            report.error("missing-metadata", f"The report is missing the metadata field {label}.")

    status = metadata.get("Status", "").strip()
    parsed["status"] = status.lower()
    if status and status.lower() not in ALLOWED_REPORT_STATUSES:
        if status.lower() in {"approved", "approve", "lgtm"}:
            report.error("approval-status", "Status must not be an approval verdict.")
        else:
            report.error("invalid-status", f"Status {status!r} must be Draft, Final, or Superseded.")

    date = metadata.get("Date", "").strip()
    if date and not DATE_RE.match(date):
        report.error("invalid-date", "Date must use YYYY-MM-DD.")

    profile = metadata.get("Profile", "").strip().lower()
    parsed["profile"] = profile
    if profile and profile not in ALLOWED_PROFILES:
        report.error("invalid-profile", "Profile must be server or desktop.")

    scope = metadata.get("Scope", "").strip().lower()
    parsed["scope"] = scope
    if scope and scope not in ALLOWED_SCOPES:
        report.error("invalid-scope", "Scope must be full, report-only, area, audit, or undo.")

    for label in ("Findings", "Actions applied", "Actions reverted"):
        raw = metadata.get(label, "").strip()
        if not raw:
            continue
        try:
            value = int(raw)
        except ValueError:
            report.error("invalid-number", f"{label} must be a non-negative integer.")
            continue
        if value < 0:
            report.error("invalid-number", f"{label} must be a non-negative integer.")
            continue
        parsed[label.lower().replace(" ", "_")] = value
    return parsed


def validate_section_markers(text: str, report: Report) -> dict[str, str]:
    markers = marker_positions(text, SECTION_MARKER_RE)
    seen: set[str] = set()
    for _, _, attributes in markers:
        section_id = attributes.get("id", "")
        if not section_id:
            report.error("missing-section-id", "A section marker is missing its id.")
            continue
        if section_id in seen:
            report.error("duplicate-section", f"Section {section_id} is defined more than once.")
        seen.add(section_id)
        if section_id not in REQUIRED_SECTIONS:
            report.warning("unknown-section", f"Unknown section id {section_id!r}.")
    for section_id in REQUIRED_SECTIONS:
        if section_id not in seen:
            report.error("missing-section", f"The report is missing the {section_id} section marker.")
    return section_bodies(text)


def validate_sections(bodies: dict[str, str], report: Report) -> None:
    for section_id in REQUIRED_SECTIONS:
        body = bodies.get(section_id, "")
        if not body:
            continue
        if len(nonempty_content_lines(body)) < MIN_CONTENT_LINES[section_id]:
            report.error(
                "empty-section",
                f"Section {section_id} needs at least {MIN_CONTENT_LINES[section_id]} content lines.",
            )


def parse_summary_bullets(text: str) -> dict[str, str]:
    patterns = {
        "environment": r"(?mi)^\s*-\s*Environment reviewed:\s*(.+?)\s*$",
        "findings": r"(?mi)^\s*-\s*Findings:\s*`?(\d+)`?\s*$",
        "critical": r"(?mi)^\s*-\s*Critical findings:\s*`?(\d+)`?\s*$",
        "important": r"(?mi)^\s*-\s*Important findings:\s*`?(\d+)`?\s*$",
        "suggestions": r"(?mi)^\s*-\s*Suggestions:\s*`?(\d+)`?\s*$",
        "applied": r"(?mi)^\s*-\s*Actions applied:\s*`?(\d+)`?\s*$",
    }
    values: dict[str, str] = {}
    for key, pattern in patterns.items():
        match = re.search(pattern, text)
        if match:
            values[key] = match.group(1).strip()
    return values


def validate_summary(
    bodies: dict[str, str],
    metadata: dict[str, str],
    parsed_metadata: dict[str, object],
    counts: dict[str, int] | None,
    report: Report,
) -> None:
    values = parse_summary_bullets(bodies.get("summary", ""))
    for key in ("environment", "findings", "critical", "important", "suggestions", "applied"):
        if key not in values:
            report.error("missing-summary-item", f"The summary is missing the {key} value.")
    if "findings" in values and "findings" in parsed_metadata:
        if values["findings"] != str(parsed_metadata["findings"]):
            report.error("summary-number-mismatch", "The summary findings count differs from the metadata.")
    if "applied" in values and "actions_applied" in parsed_metadata:
        if values["applied"] != str(parsed_metadata["actions_applied"]):
            report.error("summary-number-mismatch", "The summary applied count differs from the metadata.")
    if counts:
        for key, severity in (("critical", "critical"), ("important", "important"), ("suggestions", "suggestion")):
            if key in values and int(values[key]) != counts.get(severity, 0):
                report.error("summary-counts-mismatch", f"The summary {key} count differs from the counts marker.")


def validate_environment(bodies: dict[str, str], metadata: dict[str, str], report: Report) -> None:
    body = bodies.get("environment", "")
    markers = marker_positions(body, ENV_MARKER_RE)
    if len(markers) != 1:
        report.error("missing-environment-marker", "The environment section needs exactly one environment marker.")
        return
    attributes = markers[0][2]
    os_value = attributes.get("os", "").strip().lower()
    profile = attributes.get("profile", "").strip().lower()
    arch = attributes.get("arch", "").strip()
    if os_value not in ALLOWED_OS:
        report.error("invalid-os", "Environment marker os must be windows, macos, linux, or freebsd.")
    if profile not in ALLOWED_PROFILES:
        report.error("invalid-profile", "Environment marker profile must be server or desktop.")
    if not arch:
        report.error("missing-arch", "Environment marker needs an arch value.")
    metadata_profile = metadata.get("Profile", "").strip().lower()
    if profile and metadata_profile and profile != metadata_profile:
        report.error("profile-mismatch", "Environment marker profile and metadata disagree.")
    metadata_os = metadata.get("OS", "").strip().lower()
    if os_value and metadata_os and os_value not in metadata_os:
        report.error("os-mismatch", "Environment marker os and metadata OS disagree.")
    if "recovery" not in body.lower() and "snapshot" not in body.lower():
        report.warning("missing-recovery-note", "The environment section should record the recovery point.")


def validate_findings(findings: list[Finding], report: Report) -> dict[str, int]:
    counts = {severity: 0 for severity in ALLOWED_SEVERITIES}
    seen_ids: set[str] = set()
    previous_number = 0
    for finding in findings:
        location = finding.finding_id or "report"
        if not finding.finding_id:
            report.error("missing-finding-id", "A finding marker is missing its id.")
            continue
        match = FINDING_ID_RE.match(finding.finding_id)
        if not match:
            report.error("invalid-finding-id", f"Finding ID {finding.finding_id} must match SG-NNN.")
            continue
        number = int(match.group(1))
        if finding.finding_id in seen_ids:
            report.error("duplicate-finding-id", f"Finding ID {finding.finding_id} is duplicated.")
        seen_ids.add(finding.finding_id)
        if number <= previous_number:
            report.error("finding-order", f"Finding {finding.finding_id} is not in increasing order.")
        elif number != previous_number + 1:
            report.warning("finding-gap", f"Finding IDs jump from {previous_number:03d} to {number:03d}.")
        previous_number = number
        if not finding.title:
            report.error("missing-finding-title", f"Finding {finding.finding_id} needs a title.")

        area = finding.attributes.get("area", "").strip().lower()
        if area not in ALLOWED_AREAS:
            report.error("invalid-area", f"Finding {finding.finding_id} has invalid area {area!r}.")
        severity = finding.severity
        if severity not in ALLOWED_SEVERITIES:
            report.error("invalid-severity", f"Finding {finding.finding_id} has invalid severity {severity!r}.")
        else:
            counts[severity] += 1
        status = finding.status
        if status not in ALLOWED_STATUSES:
            report.error("invalid-status", f"Finding {finding.finding_id} has invalid status {status!r}.")
        reversible = finding.reversible
        if reversible not in {"true", "false"}:
            report.error("invalid-reversible", f"Finding {finding.finding_id} needs reversible=true or false.")
        if area and finding.section_id != "findings":
            report.error("finding-section-mismatch", f"Finding {finding.finding_id} is outside the findings section.")

        for field_name, minimum in FIELD_MIN_LENGTHS.items():
            if len(finding.fields.get(field_name, "")) < minimum:
                report.error(
                    f"missing-{field_name.replace(' ', '-')}",
                    f"Finding {finding.finding_id} needs a substantive {field_name} field.",
                    location,
                )

        for field_name in ("area", "severity", "status", "reversible"):
            marker_value = finding.attributes.get(field_name, "").strip().lower()
            field_value = finding.fields.get(field_name, "").strip().lower()
            if marker_value and field_value and marker_value != field_value:
                report.warning(
                    f"{field_name}-mismatch",
                    f"Finding {finding.finding_id} marker {field_name} differs from the {field_name} field.",
                )

        undo = finding.fields.get("undo command", "").strip().lower()
        backup = finding.fields.get("backup path", "").strip().lower()
        if reversible == "true" and undo in NONE_VALUES:
            report.error("missing-undo-command", f"Reversible finding {finding.finding_id} needs an undo command.")
        if reversible == "false":
            if undo not in NONE_VALUES:
                report.warning("irreversible-undo", f"Irreversible finding {finding.finding_id} lists an undo command.")
            lowered = finding.body.lower()
            if "loss" not in lowered and "irreversible" not in lowered:
                report.warning(
                    "missing-irreversible-note",
                    f"Irreversible finding {finding.finding_id} should state the exact loss.",
                )
        if status == "applied" and backup in NONE_VALUES:
            report.warning(
                "missing-backup",
                f"Applied finding {finding.finding_id} should record a backup path or a documented reason.",
            )
    return counts


def validate_validation_section(bodies: dict[str, str], parsed_metadata: dict[str, object], report: Report) -> None:
    body = bodies.get("validation", "")
    checkboxes = len(CHECKBOX_RE.findall(body))
    if checkboxes < 4:
        report.error("missing-validation", "The validation section needs at least four checkboxes.")
    lowered = body.lower()
    if "consent" not in lowered and "approved" not in lowered:
        report.warning("missing-validation-consent", "The validation section should mention item consent.")
    if "recovery" not in lowered and "snapshot" not in lowered:
        report.warning("missing-validation-recovery", "The validation section should mention the recovery point.")
    if "log" not in lowered:
        report.warning("missing-validation-log", "The validation section should mention the audit log.")
    if parsed_metadata.get("scope") == "report-only" and "log" not in lowered:
        report.warning("missing-report-only-log", "A report-only session should state that no log entry was written.")


def validate_actions(bodies: dict[str, str], findings: list[Finding], report: Report) -> None:
    body = bodies.get("actions", "")
    log_ids = LOG_ID_RE.findall(body)
    applied = [finding for finding in findings if finding.status == "applied"]
    for finding in applied:
        if finding.finding_id not in body:
            report.error("missing-action-row", f"Applied finding {finding.finding_id} is missing from the actions table.")
    if applied and not log_ids:
        report.error("missing-log-reference", "Applied findings need at least one SG-YYYYMMDD-NNN log reference.")
    for log_id in log_ids:
        if f"`{log_id}`" not in body:
            report.warning("unformatted-log-reference", f"Log reference {log_id} should be in code formatting.")


def validate_evidence(bodies: dict[str, str], report: Report) -> None:
    body = bodies.get("evidence", "")
    lowered = body.lower()
    if "command" not in lowered and "observed" not in lowered and "output" not in lowered:
        report.error("missing-evidence-source", "The evidence section must record a command or observed output.")
    if "limitation" not in lowered:
        report.warning("missing-limitations", "The evidence section should state limitations.")


def validate_traceability(bodies: dict[str, str], findings: list[Finding], report: Report) -> None:
    traceability = bodies.get("traceability", "")
    if "finding" not in traceability.lower():
        report.error("missing-traceability-table", "The traceability section needs a table with a Finding column.")
        return
    for finding in findings:
        if not finding.finding_id:
            continue
        occurrences = traceability.count(finding.finding_id)
        if occurrences == 0:
            report.error("missing-traceability", f"Finding {finding.finding_id} is missing from the traceability table.")
        elif occurrences > 1:
            report.warning("duplicate-traceability", f"Finding {finding.finding_id} appears more than once in traceability.")


def validate_approval(text: str, parsed_metadata: dict[str, object], report: Report) -> None:
    if parsed_metadata.get("status") in {"approved", "approve", "lgtm"}:
        report.error("approval-verdict", "The report must not contain an approval verdict.")
    if re.search(r"(?mi)^\s*-\s*Verdict:\s*approved\b", text):
        report.error("approval-verdict", "The report must not contain an approval verdict.")
    for pattern, label in ((r"\bLGTM\b", "LGTM"), (r"\bShip it\b", "Ship it")):
        if re.search(pattern, text, re.IGNORECASE):
            report.warning("approval-language", f"The report contains approval language: {label}.")


def strip_fenced_code(text: str) -> str:
    return re.sub(r"(?ms)^```.*?^```\s*$", "", text)


def strip_inline_code(text: str) -> str:
    return re.sub(r"`[^`\n]+`", "", text)


def strip_comments(text: str) -> str:
    return re.sub(r"(?s)<!--.*?-->", "", text)


def scan_placeholders(text: str, report: Report) -> None:
    cleaned = strip_inline_code(strip_fenced_code(strip_comments(text)))
    for match in PLACEHOLDER_RE.finditer(cleaned):
        line = cleaned.count("\n", 0, match.start()) + 1
        report.error(
            "placeholder",
            f"The report contains unresolved placeholder {match.group(0)!r}.",
            f"report:{line}",
        )


def scan_secrets(text: str, report: Report) -> None:
    for name, pattern in SECRET_PATTERNS:
        for match in pattern.finditer(text):
            line = text.count("\n", 0, match.start()) + 1
            report.error("secret", f"The report contains a possible {name}. Redact it.", f"report:{line}")


def validate_report(text: str, report: Report, min_findings: int = 0) -> None:
    artifact = ARTIFACT_MARKER_RE.search(text)
    if not artifact:
        report.error("missing-artifact-marker", "The report is missing the sysguard:artifact marker.")
    else:
        attributes = parse_attributes(artifact.group(1))
        if attributes.get("type") != "report":
            report.error("wrong-artifact-type", "The artifact type must be report.")
        if attributes.get("version") != "1":
            report.warning("artifact-version", "The report uses an unknown artifact version.")

    metadata = parse_metadata(text)
    parsed_metadata = validate_metadata(metadata, report)
    bodies = validate_section_markers(text, report)
    validate_sections(bodies, report)
    counts = parse_counts(text, report)
    findings = parse_findings(text)
    actual_counts = validate_findings(findings, report)

    if counts is not None:
        for severity in ALLOWED_SEVERITIES:
            if severity in counts and actual_counts[severity] != counts[severity]:
                report.error(
                    "counts-mismatch",
                    f"Counts marker says {severity}={counts[severity]} but {actual_counts[severity]} findings have that severity.",
                )

    if "findings" in parsed_metadata and parsed_metadata["findings"] != len(findings):
        report.error("findings-mismatch", "Metadata Findings does not match the number of finding markers.")

    applied_id = "actions_applied"
    applied_count = sum(1 for finding in findings if finding.status == "applied")
    if applied_id in parsed_metadata and parsed_metadata[applied_id] != applied_count:
        report.error("applied-mismatch", "Actions applied does not match the number of applied findings.")
    reverted_count = sum(1 for finding in findings if finding.status == "reverted")
    if "actions_reverted" in parsed_metadata and parsed_metadata["actions_reverted"] != reverted_count:
        report.error("reverted-mismatch", "Actions reverted does not match the number of reverted findings.")

    validate_summary(bodies, metadata, parsed_metadata, counts, report)
    validate_environment(bodies, metadata, report)
    validate_validation_section(bodies, parsed_metadata, report)
    validate_actions(bodies, findings, report)
    validate_evidence(bodies, report)
    validate_traceability(bodies, findings, report)
    validate_approval(text, parsed_metadata, report)
    parse_questions(text, report)
    scan_placeholders(text, report)
    scan_secrets(text, report)

    if parsed_metadata.get("scope") == "report-only" and applied_count:
        report.error("report-only-applied", "A report-only session must not contain applied findings.")

    if len(findings) < min_findings:
        report.error("insufficient-findings", f"The report has {len(findings)} findings but at least {min_findings} are required.")

    report.stats.update(
        {
            "findings": len(findings),
            "applied": applied_count,
            "reverted": reverted_count,
            "critical": actual_counts["critical"],
            "important": actual_counts["important"],
            "suggestion": actual_counts["suggestion"],
        }
    )


def validate_files(paths: Iterable[Path], report: Report, min_findings: int = 0) -> None:
    files = list(paths)
    report.stats["files"] = len(files)
    for key in ("findings", "applied", "reverted", "critical", "important", "suggestion"):
        report.stats[key] = 0
    for path in files:
        try:
            text = path.read_text(encoding="utf-8")
        except FileNotFoundError:
            report.error("missing-file", f"Missing file: {path}", str(path))
            continue
        except OSError as error:
            report.error("unreadable-file", f"Cannot read {path}: {error}", str(path))
            continue
        sub_report = Report()
        validate_report(text, sub_report, min_findings=min_findings)
        report.errors.extend(sub_report.errors)
        report.warnings.extend(sub_report.warnings)
        for key in ("findings", "applied", "reverted", "critical", "important", "suggestion"):
            report.stats[key] = int(report.stats.get(key, 0)) + int(sub_report.stats.get(key, 0))


def format_issue(issue: Issue) -> str:
    location = f" ({issue.location})" if issue.location else ""
    return f"[{issue.level.upper()}] {issue.code}: {issue.message}{location}"


def print_report(report: Report, as_json: bool) -> None:
    if as_json:
        print(json.dumps(report.to_dict(), indent=2, ensure_ascii=False))
        return
    for issue in report.errors:
        print(format_issue(issue), file=sys.stderr)
    for issue in report.warnings:
        print(format_issue(issue), file=sys.stderr)
    print(
        f"{'PASS' if report.ok else 'FAIL'}: {report.stats.get('files', 0)} file(s), "
        f"{report.stats.get('findings', 0)} finding(s), "
        f"{report.stats.get('critical', 0)} critical, "
        f"{report.stats.get('important', 0)} important, "
        f"{report.stats.get('suggestion', 0)} suggestion; "
        f"{len(report.errors)} error(s), {len(report.warnings)} warning(s)."
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Validate a SysGuard Markdown report.")
    parser.add_argument("paths", nargs="+", help="Path(s) to the SysGuard report")
    parser.add_argument("--strict", action="store_true", help="Treat warnings as failures")
    parser.add_argument("--json", action="store_true", help="Emit a JSON report")
    parser.add_argument("--min-findings", type=int, default=0, help="Minimum number of finding entries")
    return parser


def main(argv: Iterable[str] | None = None) -> int:
    args = build_parser().parse_args(list(argv) if argv is not None else None)
    report = Report()
    validate_files([Path(path) for path in args.paths], report, min_findings=args.min_findings)
    print_report(report, args.json)
    if report.errors:
        return 1
    if args.strict and report.warnings:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
