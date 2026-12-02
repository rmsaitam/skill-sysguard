---
description: Run a full SysGuard diagnostic and produce a validated Markdown and HTML report.
argument-hint: "[full | report-only] [server | desktop]"
---

# SysGuard Full Diagnostic

Invoke the `sysguard` skill and follow the Light-Hand Protocol.

## Instructions

- Detect the operating system, version, architecture, profile, init system, package manager, firewall, snapshot capability, and privileges with `detect_environment.py`.
- Collect read-only evidence for disk, memory, initialize, power, apps, driver, printer, network, security, and backup.
- Triage findings as Critical, Important, or Suggestion. Present each proposed action alone with What will be done, Impact/Risk, Reversible, and a Confirmation question.
- Never accept a bulk approval. Record declined items as skipped.
- Before the first change, run `sysguard_log.py init`, create or verify a snapshot or restore point, and confirm `~/.sysguard/logs/` and `~/.sysguard/backups/`.
- Execute one approved action at a time, append the JSONL log entry, and verify the result.
- Write the report under `~/.sysguard/reports/YYYY-MM-DD_HHMMSS/`, render the HTML companion, update `latest.md` and `latest.html`, and validate the Markdown:

  ```bash
  python3 skills/sysguard/scripts/validate_report.py SYSGUARD-REPORT.md
  ```

- Use the report-only mode when no system change is allowed.
- Report the platform, profile, counts by severity, log path, report path, recovery point, limitations, and remaining risks.
