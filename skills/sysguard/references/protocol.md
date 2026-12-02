# Light-Hand Protocol

The protocol is mandatory for every SysGuard execution. It has three obligations: look before touching, ask before acting, and always provide a way back.

## 1. Look before touching

Collect evidence without modifying the system:

- read metrics, service state, logs, and inventory;
- use read-only commands such as `df`, `zfs list`, `zpool status`, `free`, `vmstat`, `sysctl`, `systemctl status`, `launchctl list`, `Get-CimInstance`, `pkg audit`, `kldstat`, `netstat`, `sockstat`, `ss`, and `ip`;
- record the exact command and the observed output;
- adapt to the platform and to the server or desktop profile;
- do not install, delete, stop, disable, or reconfigure anything in this phase.

If a read-only command needs elevation, ask before running it. On a server, prefer non-disruptive alternatives.

## 2. Ask before acting

Every proposed action is presented alone and approved alone. The presentation has four fields:

- **What will be done**: the exact command or change;
- **Impact/Risk**: what can break, slow down, or be lost;
- **Reversible**: `yes` or `no`, with the backup, snapshot, or restore point;
- **Confirmation question**: a direct question about this single item.

Rules:

- Never offer "approve all", "apply everything", or a bulk confirmation.
- Never treat silence, a general "ok", or a prior approval as consent for another item.
- Explain terms when asked: DNS, startup item, print spooler, `rc.conf`, `pf`, `pkg audit`, ZFS, restore point, quarantine.
- If the user declines, record `status=skipped` and continue with the next item.
- If the user asks to pause, stop and summarize the current state.

## 3. Always provide a way back

### 3.1 Recovery point

Before the first real change of the day, create or verify a recovery point when the platform and filesystem support it:

| Platform | Recovery point |
| --- | --- |
| Windows | System Restore checkpoint with `Checkpoint-Computer` when System Restore is enabled |
| macOS | Local APFS snapshot with `tmutil localsnapshot` and, when available, a Time Machine backup |
| Linux | Timeshift, Snapper, or a Btrfs subvolume snapshot; LVM snapshot when configured |
| FreeBSD | ZFS snapshot with `zfs snapshot`, and a boot environment with `bectl` before boot changes |

Record the recovery point in the report and in the log. If no recovery point is possible, state that limitation and require explicit approval before any irreversible action.

### 3.2 Directories

Ensure these exist before the first change:

```text
~/.sysguard/logs/
~/.sysguard/backups/
```

Use `python3 skills/sysguard/scripts/sysguard_log.py init`.

### 3.3 JSONL audit log

Append one valid JSON object per executed action to `~/.sysguard/logs/YYYY-MM-DD.jsonl`:

```json
{"id":"SG-20261202-001","ts":"2026-12-02T14:30:00Z","skill":"sysguard-disk","action":"delete-cache","target":"/var/cache/app","backup_path":null,"undo_command":"mkdir -p /var/cache/app","reversible":true,"undone":false}
```

Required fields:

| Field | Meaning |
| --- | --- |
| `id` | Stable ID in the form `SG-YYYYMMDD-NNN` |
| `ts` | UTC ISO-8601 timestamp |
| `skill` | Area command that performed the action, such as `sysguard-network` |
| `action` | Short action name |
| `target` | File, service, setting, device, or package |
| `backup_path` | Backup path under `~/.sysguard/backups/`, or `null` |
| `undo_command` | Command that reverses the action, or `null` when irreversible |
| `reversible` | `true` or `false` |
| `undone` | `false` for a new action; reversal is recorded by a separate undo entry |

Rules:

- The log is append-only. Never rewrite or delete a line.
- Redact secrets and personal data before writing.
- Mark `reversible: false` before asking for consent on an irreversible action.
- The scripts never run `undo_command`; they only print it for the agent to execute after consent.

### 3.4 Backups

When an action changes a file or configuration, copy the original to `~/.sysguard/backups/` and record the path in `backup_path`. Name backups with the date, action ID, and target basename.

## 4. Irreversible actions

An action is irreversible when no recovery point and no command can restore the prior state. Examples: deleting data without a backup, removing a package whose configuration is not saved, or changing a remote firewall rule without a tested rollback.

For an irreversible action:

1. Set `reversible: false`.
2. Explain the exact loss.
3. Ask for a second confirmation that names the loss.
4. Record the approval in the report.
5. Never mark it as recoverable in the log.

## 5. Execution cycle

For each approved item:

1. Re-read the target and confirm it matches the evidence.
2. Execute only the approved command.
3. Append the log entry immediately.
4. Verify with a read-only check.
5. Record the result in the report.
6. Move to the next item only after the current item is verified.

## 6. Stop conditions

Stop and ask when:

- the platform or profile is unclear;
- the command would interrupt remote connectivity;
- the target no longer matches the evidence;
- a recovery point is missing for a risky action;
- the user has not answered the confirmation for this item;
- the action fails or produces an unexpected result.
