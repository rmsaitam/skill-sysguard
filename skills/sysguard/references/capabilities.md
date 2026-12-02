# Capabilities and Area Playbooks

Each area follows the same cycle: read-only evidence, triage, item-by-item consent, recovery point, one action, log, verify.

## Severity calibration

| Severity | Meaning | Examples |
| --- | --- | --- |
| `critical` | Loss of data, outage, security exposure, or unbootable system is likely | Full disk, failed boot service, disabled firewall on an exposed host, no working backup for active data |
| `important` | Degraded performance, elevated risk, or a broken workflow | High swap use, stuck print queue, recurring packet loss, outdated vulnerable package |
| `suggestion` | Optimization or hygiene with low risk | Unused package, non-essential startup item, power tuning, stale cache |

Raise severity when the finding affects availability, data integrity, or remote access. Do not lower it because the fix is inconvenient.

## /sysguard-disk

### Evidence

- Linux and macOS: `df -h`, `df -i`, `du -xh --max-depth=2 /` on selected paths, `lsblk`, `findmnt`.
- FreeBSD: `df -h`, `gpart show`, `zpool list`, `zpool status`, `zfs list -o name,used,avail,refer,mountpoint`, `zfs list -t snapshot`.
- Windows: `Get-Volume`, `Get-Disk`, `Get-ChildItem` size scans.

Identify full filesystems, inodes or datasets near capacity, pool health, and the largest consumers. Do not delete anything during evidence collection.

### Safe actions

- clear a documented cache directory after confirming the application can rebuild it;
- rotate or compress oversized logs with a backup;
- remove old snapshots after the user confirms the retention policy;
- move data to another dataset or volume.

Never delete user data, database files, or boot environments. A dataset or partition resize is `critical` and needs a tested recovery path.

## /sysguard-memory

### Evidence

- `free -h`, `vmstat 1 5`, `/proc/meminfo`, `ps` sorted by RSS;
- FreeBSD: `sysctl vm.stats`, `top -b`, ZFS ARC via `sysctl kstat.zfs.misc.arcstats`;
- macOS: `vm_stat`, `memory_pressure`, `top -l 1`;
- Windows: `Get-CimInstance Win32_OperatingSystem`, `Get-Process` sorted by working set.

Distinguish real pressure from caches such as ZFS ARC or the page cache. Do not disable ARC blindly.

### Safe actions

- reduce a misconfigured service worker count after approval;
- clear a documented application cache;
- tune ARC only with a documented memory budget and a rollback value;
- add swap only when storage and performance impact are acceptable.

## /sysguard-initialize

### Evidence

- Linux: `systemctl list-unit-files --state=enabled`, `systemctl --failed`.
- macOS: `launchctl list`, `~/Library/LaunchAgents`, `/Library/LaunchAgents`, `/Library/LaunchDaemons`.
- Windows: `Get-Service`, `Get-ScheduledTask`, startup commands.
- FreeBSD: `service -e`, `sysrc -a`, `/etc/rc.conf`, `/usr/local/etc/rc.d/`, desktop autostart files.

### Safe actions

- disable a non-essential startup item and record the exact re-enable command;
- stop a service without disabling it when only a temporary change is needed;
- remove a stale autostart entry after backing it up.

Never disable SSH, networking, the package manager, the firewall, or a boot-critical service on a remote server without a tested recovery path.

## /sysguard-power

### Evidence

- FreeBSD: `sysctl dev.cpu`, `sysctl hw.acpi`, `powerd` state, `sysctl machdep.tsc_freq`.
- Linux: `powerprofilesctl`, `tlp-stat`, `systemctl status power-profiles-daemon`, thermal zones.
- macOS: `pmset -g`, `pmset -g batt`, `pmset -g therm`.
- Windows: `powercfg /getactivescheme`, `powercfg /batteryreport`, `powercfg /energy`.

### Safe actions

- switch a desktop power plan after approval;
- adjust a sleep or display timeout;
- restart a stalled power daemon;
- clean ventilation only when the user can physically access the hardware.

Do not change server power policy or thermal limits without vendor guidance.

## /sysguard-apps

### Evidence

- FreeBSD: `pkg info`, `pkg audit -F`, `pkg audit`, `pkg autoremove --dry-run`.
- Linux: native manager queries, orphan lists, repository health.
- macOS: `brew list`, `brew outdated`, `brew cleanup --dry-run`.
- Windows: `winget list`, `Get-Package`, installed programs.

### Safe actions

- remove an unused application after confirming no dependency needs it;
- clean a package cache;
- update a vulnerable package with a rollback plan.

Package removal can be irreversible when configuration is lost. Back up configuration first and warn that the log cannot restore a removed package automatically.

## /sysguard-driver

### Evidence

- FreeBSD: `kldstat`, `pciconf -lv`, `usbconfig`, `dmesg` filtered for errors.
- Linux: `lsmod`, `lspci -k`, `lsusb`, `dmesg`, `libinput list-devices`.
- macOS: `system_profiler SPUSBDataType`, `kextstat`, `log show` filtered.
- Windows: `Get-PnpDevice`, Device Manager status, `pnputil /enum-devices`.

### Safe actions

- re-enable a disabled device;
- reload a kernel module with a known-good fallback;
- restart an input service for a touchpad or mouse.

A driver or kernel module change on a server can break storage or networking. Require a recovery point and a second confirmation.

## /sysguard-printer

### Evidence

- Linux and FreeBSD: `lpstat -t`, `lpq`, `cupsctl`, `service cupsd status` or `service lpd status`.
- macOS: `lpstat -t`, `cupsctl`, `system_profiler SPPrintersDataType`.
- Windows: `Get-Printer`, `Get-PrintJob`, spooler service state.

### Safe actions

- restart the print service;
- cancel a stuck job after warning that pending jobs will be lost;
- clear a spool directory after backup.

Cancelling jobs is irreversible for the queued documents. State that loss explicitly.

## /sysguard-network

### Evidence

- local link: `ip -s link`, `ifconfig`, `ethtool -S`, interface errors;
- local loss: `ping` the gateway and a local peer;
- external loss: `ping` a stable external host;
- latency: `ping`, `mtr` when available;
- DNS: `cat /etc/resolv.conf`, `drill`, `dig`, `nslookup`, `resolvectl status`, `scutil --dns`;
- routes: `ip route`, `netstat -rn`, `route print`;
- sockets: `ss -tulpn`, `sockstat`.

Compare local versus external loss to separate LAN, ISP, and DNS problems.

### Safe actions

- flush a DNS cache after approval;
- restart a network service with a rollback path;
- correct a DNS resolver setting with a backup;
- renew a DHCP lease on a desktop.

Never change a remote server's network or firewall without a tested out-of-band recovery path.

## /sysguard-security

### Evidence

- firewall state: `pfctl -s info`, `ipfw list`, `ufw status`, `firewall-cmd`, `nft list ruleset`, `Get-NetFirewallProfile`;
- antivirus: Defender, ClamAV, or endpoint agent status;
- advisories: `pkg audit`, `apt list --upgradable`, `dnf updateinfo`, `brew outdated`;
- proxy: environment variables and system settings;
- browser extensions: list installed extensions and permissions;
- processes: unusual parent, high CPU, unexpected network listeners, unsigned binaries.

### Safe actions

- enable or tighten a firewall rule after approval;
- update a vulnerable package;
- quarantine a suspicious file after backup;
- remove an unknown browser extension with user confirmation.

Never disable security controls. Never run a suspicious binary to "see what it does". Use read-only inspection and, when needed, an isolated environment.

## /sysguard-backup

### Evidence

- snapshots: ZFS, Btrfs, LVM, APFS, Time Machine;
- restore points: Windows System Restore;
- real file backups and their last successful run;
- restore test history;
- off-device and off-site copies.

### Safe actions

- create a snapshot before a risky change;
- start a documented backup job;
- fix a backup schedule after approval.

A snapshot is not a backup. State the gap between snapshot coverage and real user-file backup, and recommend an off-device copy.
