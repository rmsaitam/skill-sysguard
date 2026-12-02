---
description: Evaluate RAM, swap, ARC, pressure, and the top recurring memory consumers.
argument-hint: "[server | desktop]"
---

# SysGuard Memory

Invoke the `sysguard` skill in the **memory** area.

## Instructions

- Detect the environment with `detect_environment.py`.
- Collect read-only evidence: `free -h`, `vmstat`, `/proc/meminfo`, `ps` sorted by RSS, `top -b`, `vm_stat`, `memory_pressure`, `Get-CimInstance Win32_OperatingSystem`, and FreeBSD `sysctl`/ZFS ARC statistics.
- Separate real memory pressure from cache such as ZFS ARC or the page cache.
- Triage as Critical, Important, or Suggestion. Do not disable ARC blindly.
- Ask for consent item by item before changing worker counts, swap, or tunables.
- Back up configuration, append the action with `sysguard_log.py`, and verify the result with a read-only check.
- End with remaining risks and the next safe step.
