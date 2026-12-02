---
description: Measure local and external packet loss, latency, DNS performance, and interface errors.
argument-hint: "[host]"
---

# SysGuard Network

Invoke the `sysguard` skill in the **network** area.

## Instructions

- Detect the environment with `detect_environment.py`.
- Collect read-only evidence: interface counters, gateway and local peer ping, external ping, `mtr` when available, `ip route`, `netstat -rn`, `ss -tulpn`, `sockstat`, and DNS resolution with `drill`, `dig`, `resolvectl`, or `scutil --dns`.
- Compare local versus external loss to separate LAN, ISP, and DNS problems.
- Triage as Critical, Important, or Suggestion.
- Ask for consent item by item before flushing DNS, restarting a network service, or changing a resolver.
- Never change a remote server's network or firewall without a tested out-of-band recovery path and a second confirmation.
- Append the action with `sysguard_log.py` and verify connectivity.
- End with remaining risks and the next safe step.
