---
description: Check power policy, battery health, thermal indicators, and ventilation signals.
argument-hint: "[desktop | server]"
---

# SysGuard Power

Invoke the `sysguard` skill in the **power** area.

## Instructions

- Detect the environment with `detect_environment.py`.
- Collect read-only evidence: FreeBSD `powerd` and `sysctl` thermal values, Linux power profiles and thermal zones, macOS `pmset`, and Windows `powercfg` reports.
- Identify battery wear, thermal throttling, aggressive sleep policy, and blocked ventilation.
- Triage as Critical, Important, or Suggestion.
- Ask for consent item by item before changing a power plan, sleep timeout, or daemon state.
- Do not change server power policy or thermal limits without vendor guidance.
- Back up the setting, append the action with `sysguard_log.py`, and verify the new policy.
- End with remaining risks and the next safe step.
