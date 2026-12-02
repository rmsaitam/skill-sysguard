# Environment Detection

Detect the environment before any area diagnostic. The goal is to choose safe commands and to know whether the machine is a server or a desktop.

## 1. Record the basics

Collect and record:

- operating system name and version;
- kernel and architecture;
- hostname and time zone;
- init and service manager;
- package manager and update mechanism;
- firewall and antivirus or endpoint protection;
- filesystem and snapshot capability;
- current user and privileges;
- profile: server or desktop.

Use `python3 skills/sysguard/scripts/detect_environment.py --json` for a read-only snapshot. The script reads platform metadata, a few standard files, and tool availability. It does not change anything.

## 2. Platform matrix

### Windows

| Concern | Read-only command |
| --- | --- |
| OS and build | `Get-CimInstance Win32_OperatingSystem` |
| Hardware | `Get-CimInstance Win32_ComputerSystem` |
| Services | `Get-Service` |
| Scheduled tasks | `Get-ScheduledTask` |
| Defender | `Get-MpComputerStatus` |
| Firewall | `Get-NetFirewallProfile` |
| Disks | `Get-Volume`, `Get-Disk` |
| Startup | `Get-CimInstance Win32_StartupCommand` |
| Power | `powercfg /batteryreport`, `powercfg /energy` |
| Restore points | `Get-ComputerRestorePoint` |

Elevation is required for many changes. Ask before opening an elevated shell.

### macOS

| Concern | Read-only command |
| --- | --- |
| OS version | `sw_vers` |
| Hardware | `system_profiler SPHardwareDataType` |
| Services | `launchctl list` |
| Packages | `brew list`, `brew outdated` |
| Firewall | `pfctl -s info`, `socketfilterfw --getglobalstate` |
| Gatekeeper | `spctl --status` |
| Power | `pmset -g`, `pmset -g batt` |
| Disks | `df -h`, `diskutil list` |
| Snapshots | `tmutil listlocalsnapshots /` |
| Network | `ifconfig`, `netstat -rn`, `scutil --dns` |

### Linux

| Concern | Read-only command |
| --- | --- |
| OS release | `cat /etc/os-release` |
| Kernel | `uname -a` |
| Services | `systemctl --failed`, `systemctl list-units --type=service` |
| Packages | `apt`, `dnf`, `pacman`, or the native manager |
| Firewall | `ufw status`, `firewall-cmd --state`, `nft list ruleset` |
| Disks | `df -h`, `lsblk`, `findmnt` |
| Memory | `free -h`, `vmstat 1 5` |
| Network | `ip addr`, `ip route`, `ss -tulpn` |
| Snapshots | `btrfs subvolume list /`, `lvs`, `snapper list` |

### FreeBSD

| Concern | Read-only command |
| --- | --- |
| OS version | `freebsd-version`, `uname -a` |
| Boot services | `service -e`, `sysrc -a` |
| `rc.conf` | `cat /etc/rc.conf` |
| Third-party services | `ls /usr/local/etc/rc.d/` |
| Packages | `pkg info`, `pkg audit -F` then `pkg audit` |
| Kernel modules | `kldstat` |
| Tunables | `sysctl -a` (filter the output) |
| Disks | `df -h`, `gpart show` |
| ZFS | `zpool list`, `zpool status`, `zfs list`, `zfs list -t snapshot` |
| Boot environments | `bectl list` |
| Firewall | `pfctl -s info`, `ipfw list` |
| Network | `netstat -rn`, `sockstat -4 -6`, `ifconfig` |
| DNS | `cat /etc/resolv.conf`, `drill example.com` |
| Desktop autostart | `~/.config/autostart/*.desktop`, `.xinitrc`, `.xsession` |

FreeBSD servers and desktops share the base tools. On a desktop, also inspect the graphical session and autostart files.

## 3. Profile: server or desktop

Prefer the user's answer. Use these signals only as supporting evidence:

- a server usually has no active graphical session, runs exposed services, and prioritizes uptime;
- a desktop usually has a display manager, a logged-in graphical user, battery or audio devices, and interactive applications;
- a FreeBSD server commonly has `pf` or `ipfw`, `sshd`, and ZFS pools; a FreeBSD desktop may also have `xorg`, a display manager, and autostart entries.

When the signal is ambiguous, ask. Do not assume server or desktop from the OS name alone.

## 4. Privileges

Record whether the session is elevated:

- Windows: administrator token, not just a member of the Administrators group;
- macOS: `sudo -n true` succeeds or the user is root;
- Linux: effective UID is 0;
- FreeBSD: effective UID is 0.

If elevation is required, ask before using it. On a remote server, explain the connectivity risk before any network or firewall change.

## 5. Snapshot capability

Record whether a real recovery point exists:

- ZFS pool and dataset names, and whether snapshots are allowed;
- Btrfs subvolume and available free space;
- LVM volume group and free extents;
- APFS and local snapshot support;
- Windows System Restore state.

A snapshot is not a backup. Record the distinction in the backup area.
