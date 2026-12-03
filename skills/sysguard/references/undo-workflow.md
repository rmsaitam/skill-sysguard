# Undo Workflow

Undo planning is explicit and item-by-item. It is never automatic and never bulk. The skill prints planning notes for the user and never runs them.

## 1. Read the log

```bash
python3 skills/sysguard/scripts/sysguard_log.py undo-plan --date 2026-12-02
```

The command lists only entries that are:

- recorded for the requested date;
- marked `reversible: true`;
- not already undone.

The command is read-only. It prints the `undo_command` note but never runs it.

## 2. Show the plan

For each candidate, present:

- **What will be done**: the recorded `undo_command` note;
- **Impact/Risk**: what the user-side rollback can affect;
- **Reversible**: whether the rollback itself can be undone;
- **Confirmation question**: a yes/no question for this single item.

Do not combine items. If a note looks broader than the original proposal, stop and ask for a corrected note instead of suggesting a broader command.

## 3. Never plan an irreversible item

Entries with `reversible: false` are excluded from the plan. Do not reconstruct them from guesswork. Report the limitation and recommend the proper restore source.

## 4. Verify the plan

- confirm the current read-only state matches the recorded target;
- check that no new warning or error appeared;
- record the verification in the report;
- if a read-only check fails, stop, record `status=failed`, and escalate.

## 5. Report

Update the report actions table:

- mark the original finding `reverted` only after the user confirms the rollback;
- keep the original log entry intact;
- add the reversal log ID supplied by the user;
- state any residual risk.
