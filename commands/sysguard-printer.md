---
description: Check printer status and unblock print queues while warning about pending jobs.
argument-hint: "[queue]"
---

# SysGuard Printer

Invoke the `sysguard` skill in the **printer** area.

## Instructions

- Detect the environment with `detect_environment.py`.
- Collect read-only evidence: `lpstat -t`, `lpq`, `cupsctl`, and the print service state on Linux and FreeBSD; `system_profiler SPPrintersDataType` on macOS; `Get-Printer` and `Get-PrintJob` on Windows.
- Identify a stopped service, a stuck queue, a failed job, or a missing driver.
- Triage as Critical, Important, or Suggestion.
- Ask for consent item by item. Cancelling a stuck job is irreversible for the queued documents; state that loss explicitly.
- Back up the spool or configuration when possible, append the action with `sysguard_log.py`, and verify the queue.
- End with remaining risks and the next safe step.
