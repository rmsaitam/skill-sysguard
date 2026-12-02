# Undo Workflow

Undo is explicit and item-by-item. It is never automatic and never bulk.

## 1. Read the log

```bash
python3 skills/sysguard/scripts/sysguard_log.py undo-plan --date 2026-12-02
```

The command lists only entries that are:

- recorded for the requested date;
- marked `reversible: true`;
- not already undone.

The command is read-only. It prints the `undo_command` but never runs it.

## 2. Show the plan

For each candidate, present:

- **What will be done**: the recorded `undo_command`;
- **Impact/Risk**: what the rollback can change;
- **Reversible**: whether the rollback itself can be undone;
- **Confirmation question**: a yes/no question for this single item.

Do not combine items. If a command looks broader than the original action, stop and ask for a corrected command instead of running it.

## 3. Execute one rollback

1. Re-read the current target and compare it with the original action.
2. Run the approved `undo_command`.
3. Verify the result with a read-only check.
4. Append the reversal record:

   ```bash
   python3 skills/sysguard/scripts/sysguard_log.py mark-undone --id SG-20261202-001 --note "cache directory restored"
   ```

The `mark-undone` command appends a record; it does not rewrite the original line. The log remains append-only.

## 4. Never undo an irreversible action

Entries with `reversible: false` are excluded from the plan. Do not attempt to reconstruct them from guesswork. Report the limitation and recommend the proper restore source.

## 5. Verify the rollback

- confirm the service or file is back to the original state;
- check that no new warning or error appeared;
- record the verification in the report;
- if the rollback fails, stop, record `status=failed`, and escalate.

## 6. Report

Update the report actions table:

- mark the original finding `reverted` when the rollback succeeded;
- keep the original log entry intact;
- add the reversal log ID;
- state any residual risk.
