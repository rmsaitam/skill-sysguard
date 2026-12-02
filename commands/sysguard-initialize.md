---
description: List boot and autostart items and propose reversible disabling of non-essential entries.
argument-hint: "[server | desktop]"
---

# SysGuard Initialize

Invoke the `sysguard` skill in the **initialize** area.

## Instructions

- Detect the environment with `detect_environment.py`.
- Collect read-only evidence: `systemctl list-unit-files --state=enabled`, `launchctl list`, Windows services and scheduled tasks, and FreeBSD `service -e`, `sysrc -a`, `/etc/rc.conf`, `/usr/local/etc/rc.d/`, plus desktop autostart files.
- Identify non-essential startup items and record the exact re-enable command for each.
- Triage as Critical, Important, or Suggestion.
- Never disable SSH, networking, the package manager, the firewall, or a boot-critical service on a remote server without a tested recovery path.
- Ask for consent item by item. Back up the original configuration, append the action with `sysguard_log.py`, and verify the service state.
- End with remaining risks and the next safe step.
