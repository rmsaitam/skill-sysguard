---
description: Check firewall, antivirus, package advisories, proxy, browser extensions, and suspicious processes.
argument-hint: "[quick | deep]"
---

# SysGuard Security

Invoke the `sysguard` skill in the **security** area.

## Instructions

- Detect the environment with `detect_environment.py`.
- Collect read-only evidence: firewall state with `pfctl`, `ipfw`, `ufw`, `firewall-cmd`, `nft`, or Windows Firewall; antivirus and endpoint status; `pkg audit` or native advisories; proxy settings; browser extensions; and unusual processes or listeners.
- Triage as Critical, Important, or Suggestion. An exposed host with no firewall is Critical.
- Never disable firewall, antivirus, Gatekeeper, SIP, secure boot, SELinux, or AppArmor.
- Never run a suspicious binary to observe it. Inspect read-only and use isolation when needed.
- Ask for consent item by item before tightening a rule, updating a package, or quarantining a file.
- Back up before a change, append the action with `sysguard_log.py`, and verify the result.
- End with remaining risks and the next safe step.
