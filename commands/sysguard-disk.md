---
description: Analyze disk space, partitions or datasets, and the largest consumers read-only first.
argument-hint: "[path]"
---

# SysGuard Disk

Invoke the `sysguard` skill in the **disk** area.

## Instructions

- Detect the environment with `detect_environment.py`; note the filesystem and ZFS or Btrfs capability.
- Collect read-only evidence: `df -h`, `df -i`, `du` on selected paths, `lsblk`, `gpart show`, `zpool list`, `zpool status`, and `zfs list` when present.
- Identify full filesystems, datasets near capacity, unhealthy pools, and the largest consumers.
- Triage as Critical, Important, or Suggestion. A full root dataset or degraded pool is Critical.
- Ask for consent item by item. Never delete user data, database files, or boot environments.
- Back up before deleting a cache or rotating logs, append the action with `sysguard_log.py`, and verify the new usage.
- Use the reversible undo command recorded in the log.
- End with remaining risks and the next safe step.
