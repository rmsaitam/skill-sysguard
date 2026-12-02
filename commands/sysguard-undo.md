---
description: Revert reversible SysGuard actions recorded in today's JSONL log.
argument-hint: "[YYYY-MM-DD] [--id SG-YYYYMMDD-NNN]"
---

# SysGuard Undo

Invoke the `sysguard` skill in **undo** mode. Undo only happens when the user explicitly asks for it.

## Instructions

- Read the day's log with:

  ```bash
  python3 skills/sysguard/scripts/sysguard_log.py undo-plan --date <YYYY-MM-DD>
  ```

- Show only reversible actions that are not already undone.
- Present each rollback alone with What will be done, Impact/Risk, Reversible, and a Confirmation question.
- Never undo an action marked `reversible: false`.
- Execute one approved rollback, verify it with a read-only check, then append the reversal record:

  ```bash
  python3 skills/sysguard/scripts/sysguard_log.py mark-undone --id <SG-ID> --note "<reason>"
  ```

- Keep the original log line intact. The log is append-only.
- If a rollback fails, stop, record the failure, and report the residual risk.
- End with the rollback result and any action that still needs manual recovery.
