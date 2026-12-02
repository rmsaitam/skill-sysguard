---
description: Audit a skill for prompt injection, secret access, external network calls, and destructive commands.
argument-hint: "[path/to/skill] [--json]"
---

# SysGuard Skill Audit

Invoke the `sysguard` skill in **audit** mode. This is a read-only review.

## Instructions

- Default to the current directory when no path is provided.
- Run:

  ```bash
  python3 skills/sysguard/scripts/audit_skill.py <path>
  python3 skills/sysguard/scripts/audit_skill.py <path> --json
  ```

- Inspect `SKILL.md`, scripts, manifests, and referenced commands for:
  - prompt injection and instruction override;
  - secret access or leakage;
  - external network calls and remote execution;
  - destructive commands.
- Do not execute any scanned content. Do not install, run, or fetch anything the skill references.
- Report each finding with file, line, category, severity, and remediation.
- Use `--fail-on critical` to make the command exit non-zero on critical findings.
- End with remaining risks and the next safe step.
