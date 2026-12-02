---
description: Run a full SysGuard diagnostic without changing any system setting.
argument-hint: "[server | desktop]"
---

# SysGuard Report-Only

Invoke the `sysguard` skill in **report-only** mode. This command performs a diagnostic and generates a report, but it makes no system change.

## Instructions

- Detect the environment with `detect_environment.py`.
- Collect read-only evidence for every requested area.
- Triage findings as Critical, Important, or Suggestion.
- Do not stop services, install or remove packages, edit configuration, change firewall rules, or create action log entries.
- Do not create a snapshot or restore point unless the user asks; no system change is planned.
- Write the report under `~/.sysguard/reports/YYYY-MM-DD_HHMMSS/`, render the HTML companion, update `latest.md` and `latest.html`, and validate the Markdown:

  ```bash
  python3 skills/sysguard/scripts/validate_report.py SYSGUARD-REPORT.md
  ```

- Set `Scope: report-only` in the report and use zero applied actions.
- End with remaining risks and the next safe step, not with an approval.
