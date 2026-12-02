---
description: Compare snapshots and restore points with real user-file backups and expose critical gaps.
argument-hint: "[path]"
---

# SysGuard Backup

Invoke the `sysguard` skill in the **backup** area.

## Instructions

- Detect the environment with `detect_environment.py`.
- Collect read-only evidence: ZFS, Btrfs, LVM, and APFS snapshots; Windows restore points; real file backups; last successful run; restore test history; off-device and off-site copies.
- Distinguish a snapshot from a real backup. A snapshot on the same pool does not protect against pool loss.
- Triage as Critical, Important, or Suggestion. Active data with no off-device backup is Critical.
- Ask for consent item by item before creating a snapshot, starting a backup job, or changing a schedule.
- Append the action with `sysguard_log.py` and verify that the snapshot or backup exists.
- End with the remaining gaps and the next safe step.
