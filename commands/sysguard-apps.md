---
description: Identify disposable or obsolete packages and warn when removal is not reversible.
argument-hint: "[package]"
---

# SysGuard Apps

Invoke the `sysguard` skill in the **apps** area.

## Instructions

- Detect the environment with `detect_environment.py`; note the package manager.
- Collect read-only evidence: `pkg info`, `pkg audit`, and `pkg autoremove --dry-run` on FreeBSD; native package queries on Linux; `brew list` and `brew outdated` on macOS; `winget list` and `Get-Package` on Windows.
- Identify orphaned, obsolete, or vulnerable packages.
- Triage as Critical, Important, or Suggestion. A vulnerable package on an exposed host is at least Important.
- Ask for consent item by item. Package removal can be irreversible when configuration is lost.
- Back up configuration first, set `reversible: false` when the log cannot restore the package, append the action with `sysguard_log.py`, and verify the result.
- End with remaining risks and the next safe step.
