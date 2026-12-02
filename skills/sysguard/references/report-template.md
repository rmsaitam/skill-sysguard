# Report Template

Copy this structure into the Markdown report. Replace the example values with evidence from the session. Preserve every HTML marker exactly. The prose is English by default; IDs, areas, severities, statuses, and marker values stay in English.

A report with findings:

````markdown
<!-- sysguard:artifact type=report version=1 -->
# SysGuard Report: web server health check

- Status: Final
- Date: 2026-12-02
- Host: web01
- OS: FreeBSD 14.1-RELEASE
- Profile: server
- Scope: full
- Findings: 2
- Actions applied: 1
- Actions reverted: 0
- Review language: English

<!-- sysguard:section id=summary -->
## Summary

The host is a FreeBSD server with a healthy ZFS pool and one full dataset.
Two findings were raised; the cache cleanup was applied after approval and the
swap tuning remains open pending a maintenance window.

- Environment reviewed: FreeBSD server
- Findings: 2
- Critical findings: 0
- Important findings: 1
- Suggestions: 1
- Actions applied: 1

<!-- sysguard:counts critical=0 important=1 suggestion=1 -->

<!-- sysguard:section id=environment -->
## Environment

<!-- sysguard:environment os=freebsd profile=server arch=amd64 -->

- Platform: FreeBSD 14.1-RELEASE on amd64.
- Init: `rc.conf` with `service -e`; package manager: `pkg`.
- Recovery point: ZFS snapshot `zroot/ROOT/default@sysguard-20261202` before changes.
- The session ran with root privileges on a server profile.

<!-- sysguard:section id=findings -->
## Findings

<!-- sysguard:finding id=SG-001 area=disk severity=important status=applied reversible=true -->
### SG-001: Application cache consumes most of the root dataset

- Area: disk
- Severity: important
- Status: applied
- Reversible: yes
- Evidence: `zfs list -o name,used,avail,refer,mountpoint` shows `/var/cache/app` at 71% of the used space.
- Impact: The dataset is close to capacity, so new logs and temporary files may fail.
- Proposed action: Delete the rebuildable cache directory after confirming the application recreates it.
- Undo command: `mkdir -p /var/cache/app`
- Backup path: `~/.sysguard/backups/20261202-SG-001-app-cache.tar.gz`
- Verification: `zfs list` shows the dataset below 60% used and `service appd restart` succeeds.

<!-- sysguard:finding id=SG-002 area=memory severity=suggestion status=open reversible=true -->
### SG-002: Swap use is higher than the workload baseline

- Area: memory
- Severity: suggestion
- Status: open
- Reversible: yes
- Evidence: `swapinfo -h` shows 38% swap use while `top -b` shows no single runaway process.
- Impact: Sustained swap use can increase latency during peak traffic.
- Proposed action: Review the application worker count and tune it during the next maintenance window.
- Undo command: restore the previous worker count from the backed-up configuration.
- Backup path: `~/.sysguard/backups/20261202-SG-002-worker.conf`
- Verification: `swapinfo -h` stays below 10% for 24 hours after the change.

<!-- sysguard:section id=actions -->
## Actions

| Action ID | Finding | Result | Log entry |
| --- | --- | --- | --- |
| SG-001 | Cache cleanup | applied and verified | `SG-20261202-001` |
| SG-002 | Swap tuning | open, awaiting maintenance window | none |

<!-- sysguard:section id=validation -->
## Validation

- [x] Environment and profile detected before any change.
- [x] ZFS snapshot created before the first change.
- [x] Each change was approved individually.
- [x] The log entry was appended with the correct reversibility flag.
- [x] The post-change check confirmed the expected result.

<!-- sysguard:section id=evidence -->
## Evidence

- Command: `zfs list -o name,used,avail,refer,mountpoint` returned the dataset usage.
- Command: `swapinfo -h` returned 38% swap use.
- Command: `service appd restart` succeeded after the cache cleanup.
- Limitations: the swap tuning needs a maintenance window and was not applied.

<!-- sysguard:section id=assumptions -->
## Assumptions

- The application recreates `/var/cache/app` on restart.
- The maintenance window will be scheduled by the owner.

### Q-001

- Question: Can the application worker count be reduced without breaking peak traffic?
- Answer: The owner will confirm during the maintenance window.

<!-- sysguard:section id=traceability -->
## Traceability

| Finding | Area | Evidence | Verification |
| --- | --- | --- | --- |
| SG-001 | disk | `zfs list` dataset usage | Dataset below 60% and service restart |
| SG-002 | memory | `swapinfo -h` output | Swap below 10% for 24 hours |
````

A clean report-only session:

````markdown
<!-- sysguard:artifact type=report version=1 -->
# SysGuard Report: desktop quick check

- Status: Final
- Date: 2026-12-02
- Host: workstation
- OS: Ubuntu 24.04
- Profile: desktop
- Scope: report-only
- Findings: 0
- Actions applied: 0
- Actions reverted: 0
- Review language: English

<!-- sysguard:section id=summary -->
## Summary

The report-only run found no actionable issues on the desktop.
No system setting was changed and no action log entry was written.

- Environment reviewed: Ubuntu desktop
- Findings: 0
- Critical findings: 0
- Important findings: 0
- Suggestions: 0
- Actions applied: 0

<!-- sysguard:counts critical=0 important=0 suggestion=0 -->

<!-- sysguard:section id=environment -->
## Environment

<!-- sysguard:environment os=linux profile=desktop arch=amd64 -->

- Platform: Ubuntu 24.04 on amd64.
- Init: `systemd`; package manager: `apt`.
- The session ran as a normal desktop user with no elevation.

<!-- sysguard:section id=findings -->
## Findings

No findings.

<!-- sysguard:section id=actions -->
## Actions

No findings.

<!-- sysguard:section id=validation -->
## Validation

- [x] Environment and profile detected.
- [x] The session was report-only and made no system change.
- [x] No action log entry was required.
- [x] The report markers and counts were checked.

<!-- sysguard:section id=evidence -->
## Evidence

- Command: `df -h`, `free -h`, `systemctl --failed`, and `ip route` returned healthy values.
- Limitations: no deep hardware diagnostic was requested.

<!-- sysguard:section id=assumptions -->
## Assumptions

- The desktop is not a shared production host.

<!-- sysguard:section id=traceability -->
## Traceability

| Finding | Area | Evidence | Verification |
| --- | --- | --- | --- |
| None | - | No findings | - |
````

Rules:

- The counts marker must match the finding markers exactly.
- The summary bullets must match the metadata and the counts marker.
- The environment marker must match the metadata OS and profile.
- `report-only` scope must not list applied actions or action log entries.
- Every finding needs a stable `SG-NNN` ID, area, severity, status, reversibility, evidence, impact, proposed action, undo command, backup path, and verification.
- The traceability table must list every finding. A clean report uses a `None` row.
- The report must not contain secrets, personal data, approval language, or unresolved placeholders.
- Use `[REDACTED]` for any sensitive value that must be mentioned.
