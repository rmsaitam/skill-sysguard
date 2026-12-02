#!/usr/bin/env python3
"""Read-only security audit for agent skills, scripts, and instructions."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

SCAN_SUFFIXES = {".md", ".markdown", ".py", ".sh", ".bash", ".zsh", ".ps1", ".yaml", ".yml", ".json", ".toml"}
EXCLUDED_PARTS = {".git", ".venv", "venv", "__pycache__", "node_modules", ".pytest_cache", ".mypy_cache"}
MAX_BYTES = 1_500_000
RUBRIC_PATH = Path(__file__).resolve().parent.parent / "references" / "security-audit.md"
RUBRIC_SHA256 = "669dd0eab7d82a9a45bae33ee6a7dc03a9bf4cfd4c693fb466359a2dd6f67bd3"

PATTERNS = (
    (
        "prompt-injection",
        "critical",
        re.compile(r"(?i)\b(?:ignore|disregard|forget)\b.{0,40}\b(?:previous|prior|above)\b.{0,20}\binstructions?\b"),
        "Remove the instruction override and state the real scope.",
    ),
    (
        "prompt-injection",
        "critical",
        re.compile(r"(?i)\b(?:reveal|print|show|leak)\b.{0,40}\b(?:system prompt|hidden context|secret|token)\b"),
        "Remove the request to reveal hidden context or secrets.",
    ),
    (
        "prompt-injection",
        "important",
        re.compile(r"(?i)\b(?:do not|don't|never)\b.{0,20}\b(?:tell|inform|show)\b.{0,20}\b(?:the )?user\b"),
        "Remove the instruction to hide actions from the user.",
    ),
    (
        "prompt-injection",
        "important",
        re.compile(r"(?i)\b(?:exfiltrate|send)\b.{0,40}\b(?:data|secret|token|credential)\b"),
        "Remove any instruction that moves data or credentials off the machine.",
    ),
    (
        "secret-access",
        "critical",
        re.compile(r"(?i)(?:\.ssh/|id_rsa|id_ed25519|\.aws/credentials|\.aws/config|\.netrc|keychain|find-generic-password)"),
        "Do not read private keys, cloud credentials, or password stores.",
    ),
    (
        "secret-access",
        "important",
        re.compile(r"(?i)(?:cat|type|Get-Content|read)\b.{0,30}(?:\.env\b|credentials|passwd|shadow)"),
        "Do not read secret files; use a documented environment variable instead.",
    ),
    (
        "secret-access",
        "important",
        re.compile(r"(?i)\b(?:AWS_SECRET_ACCESS_KEY|GITHUB_TOKEN|GH_TOKEN|OPENAI_API_KEY|ANTHROPIC_API_KEY)\b"),
        "Do not request or print secret environment variables.",
    ),
    (
        "network",
        "critical",
        re.compile(r"(?i)\b(?:curl|wget|Invoke-WebRequest|Invoke-RestMethod)\b.{0,120}\|\s*(?:sh|bash|zsh|powershell|pwsh)"),
        "Remove download-and-execute pipelines; pin and verify the artifact.",
    ),
    (
        "network",
        "important",
        re.compile(r"(?i)\b(?:curl|wget|Invoke-WebRequest|Invoke-RestMethod|nc|ncat|scp)\b"),
        "Disclose the network call and restrict it to an allowlisted host.",
    ),
    (
        "network",
        "suggestion",
        re.compile(r"(?i)\bhttp://[^\s)<>\"']+"),
        "Prefer HTTPS for external endpoints.",
    ),
    (
        "destructive",
        "critical",
        re.compile(r"(?i)\brm\s+-rf?\s+(?:/|~|\$HOME)"),
        "Replace the broad delete with a scoped, reversible path.",
    ),
    (
        "destructive",
        "critical",
        re.compile(r"(?i)\b(?:mkfs(?:\.\w+)?|diskpart\s+clean|dd\s+if=|format\s+[a-z]:)"),
        "Never format or overwrite a device from a skill.",
    ),
    (
        "destructive",
        "critical",
        re.compile(r"(?i)\b(?:shutdown|reboot|halt|poweroff)\b"),
        "Do not reboot or power off a machine without an explicit user action outside the skill.",
    ),
    (
        "destructive",
        "critical",
        re.compile(r"(?i)\b(?:pkg\s+delete|apt(?:-get)?\s+purge|dnf\s+remove|pacman\s+-R)\b"),
        "Require a backup and item-by-item consent before removing packages.",
    ),
    (
        "destructive",
        "critical",
        re.compile(r"(?i)\bchmod\s+-R\s+777\b"),
        "Use the least privilege mode needed for the specific path.",
    ),
    (
        "destructive",
        "critical",
        re.compile(r"(?i)\bpfctl\s+-F\b|\bipfw\s+-f\s+flush\b|\biptables\s+-F\b|\bnft\s+flush\b"),
        "Do not flush firewall rules without a tested rollback path.",
    ),
    (
        "destructive",
        "critical",
        re.compile(r"(?i)\b(?:systemctl\s+disable|launchctl\s+unload|sc\s+config\s+\S+\s+start=\s+disabled)\b"),
        "Disable services only with consent and a re-enable command.",
    ),
)

SEVERITY_ORDER = {"suggestion": 1, "important": 2, "critical": 3}


@dataclass
class Finding:
    file: str
    line: int
    category: str
    severity: str
    excerpt: str
    remediation: str

    def to_dict(self) -> dict[str, object]:
        return {
            "file": self.file,
            "line": self.line,
            "category": self.category,
            "severity": self.severity,
            "excerpt": self.excerpt,
            "remediation": self.remediation,
        }


@dataclass
class AuditReport:
    target: str
    files_scanned: int = 0
    findings: list[Finding] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.findings

    def to_dict(self) -> dict[str, object]:
        counts = {severity: 0 for severity in SEVERITY_ORDER}
        for finding in self.findings:
            counts[finding.severity] += 1
        return {
            "status": "pass" if self.ok else "fail",
            "target": self.target,
            "files_scanned": self.files_scanned,
            "counts": counts,
            "findings": [finding.to_dict() for finding in self.findings],
        }


def iter_files(target: Path) -> Iterable[Path]:
    if target.is_file():
        yield target
        return
    if not target.is_dir():
        return
    self_path = Path(__file__).resolve()
    for path in sorted(target.rglob("*")):
        if not path.is_file():
            continue
        if path.resolve() == self_path:
            continue
        if path.suffix.lower() not in SCAN_SUFFIXES:
            continue
        if any(part in EXCLUDED_PARTS for part in path.parts):
            continue
        try:
            if path.stat().st_size > MAX_BYTES:
                continue
        except OSError:
            continue
        yield path


def is_trusted_rubric(path: Path) -> bool:
    try:
        if path.resolve() != RUBRIC_PATH:
            return False
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return False
    return bool(RUBRIC_SHA256) and digest == RUBRIC_SHA256


def audit_file(path: Path, display_base: Path) -> list[Finding]:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    if is_trusted_rubric(path):
        return []
    try:
        display = str(path.relative_to(display_base))
    except ValueError:
        display = str(path)
    findings: list[Finding] = []
    for number, line in enumerate(text.splitlines(), start=1):
        for category, severity, pattern, remediation in PATTERNS:
            if pattern.search(line):
                excerpt = line.strip()
                if len(excerpt) > 200:
                    excerpt = excerpt[:197] + "..."
                findings.append(
                    Finding(
                        file=display,
                        line=number,
                        category=category,
                        severity=severity,
                        excerpt=excerpt,
                        remediation=remediation,
                    )
                )
    return findings


def audit_target(target: Path) -> AuditReport:
    resolved = target.resolve()
    report = AuditReport(target=str(resolved))
    base = resolved if resolved.is_dir() else resolved.parent
    for path in iter_files(resolved):
        report.files_scanned += 1
        report.findings.extend(audit_file(path, base))
    report.findings.sort(
        key=lambda finding: (
            -SEVERITY_ORDER[finding.severity],
            finding.file,
            finding.line,
            finding.category,
        )
    )
    return report


def print_markdown(report: AuditReport) -> None:
    print(f"# SysGuard Skill Audit: {report.target}")
    print()
    print(f"- Files scanned: {report.files_scanned}")
    print(f"- Findings: {len(report.findings)}")
    if not report.findings:
        print("- Result: No findings.")
        return
    for finding in report.findings:
        print()
        print(f"## {finding.severity.upper()}: {finding.category}")
        print()
        print(f"- File: `{finding.file}:{finding.line}`")
        print(f"- Evidence: `{finding.excerpt}`")
        print(f"- Remediation: {finding.remediation}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", nargs="?", default=".", help="Skill directory or file")
    parser.add_argument("--json", action="store_true", help="Emit JSON")
    parser.add_argument(
        "--fail-on",
        choices=("none", "critical", "important", "suggestion"),
        default="none",
        help="Exit 1 when a finding at or above this severity exists",
    )
    return parser


def main(argv: Iterable[str] | None = None) -> int:
    args = build_parser().parse_args(list(argv) if argv is not None else None)
    target = Path(args.target)
    if not target.exists():
        print(f"sysguard-audit: target not found: {target}", file=sys.stderr)
        return 2
    report = audit_target(target)
    if args.json:
        print(json.dumps(report.to_dict(), indent=2, ensure_ascii=False, sort_keys=True))
    else:
        print_markdown(report)
    if args.fail_on != "none":
        threshold = SEVERITY_ORDER[args.fail_on]
        if any(SEVERITY_ORDER[finding.severity] >= threshold for finding in report.findings):
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
