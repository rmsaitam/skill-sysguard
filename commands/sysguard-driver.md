---
description: Diagnose failed or disabled devices and kernel modules, then re-enable with a rollback record.
argument-hint: "[device | module]"
---

# SysGuard Driver

Invoke the `sysguard` skill in the **driver** area.

## Instructions

- Detect the environment with `detect_environment.py`.
- Collect read-only evidence: `kldstat`, `pciconf -lv`, `usbconfig`, and filtered `dmesg` on FreeBSD; `lsmod`, `lspci -k`, `lsusb`, `libinput list-devices` on Linux; `kextstat` and `system_profiler` on macOS; `Get-PnpDevice` on Windows.
- Identify failed, disabled, or missing devices and modules.
- Triage as Critical, Important, or Suggestion.
- Ask for consent item by item before reloading a module or re-enabling a device.
- A driver or kernel module change on a server can break storage or networking. Require a recovery point and a second confirmation.
- Append the action with `sysguard_log.py` and verify the device state.
- End with remaining risks and the next safe step.
