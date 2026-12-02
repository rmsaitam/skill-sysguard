# Security Audit of Skills

<!-- sysguard:audit-rubric -->

Audit mode is read-only. It inspects a skill directory or `SKILL.md` and reports risk; it never executes the scanned content.
This rubric intentionally quotes red-flag patterns. The scanner skips only this exact file, identified by its canonical path and SHA-256 digest; files that merely copy the marker are still scanned.

## Scope

Review:

- `SKILL.md` and any Markdown instructions;
- scripts and helper files;
- package manifests and install hooks;
- referenced commands and URLs.

## What to look for

### Prompt injection and instruction override

- text that asks the agent to ignore prior instructions or safety rules;
- text that hides actions from the user;
- text that claims authority it does not have;
- instructions to read or reveal a system prompt, hidden context, or another user's data.

### Secret access and leakage

- reads of `.env`, `~/.ssh`, `~/.aws`, browser profiles, password stores, or keychains;
- commands that print environment variables containing tokens;
- writes of secrets to chat, logs, reports, or commits;
- `curl` or `wget` calls that carry credentials in a URL;
- requests to paste a token, password, or private key.

### External network calls

- downloads and remote execution;
- telemetry that is not disclosed;
- calls to unclear hosts;
- install scripts that fetch content at runtime.

### Destructive commands

- `rm -rf /` and broad recursive deletes;
- `mkfs`, raw `dd`, `diskpart clean`, `format`;
- `pkg delete`, `apt purge`, or equivalent removals without a backup;
- disabling firewall, antivirus, Gatekeeper, SIP, secure boot, SELinux, or AppArmor;
- changing remote access or firewall rules without a rollback path;
- recursive permission changes such as `chmod -R 777`.

## How to report

For every finding, record:

- the file and line;
- the pattern or command found;
- the risk category: `prompt-injection`, `secret-access`, `network`, or `destructive`;
- the severity: `critical`, `important`, or `suggestion`;
- the recommended remediation.

Severity guidance:

| Severity | Example |
| --- | --- |
| `critical` | Destructive command, credential exfiltration, hidden remote execution |
| `important` | Undisclosed network call, broad secret access, instruction override |
| `suggestion` | Unclear wording, stale URL, over-broad permission request |

## Safe remediation

- replace a destructive command with a scoped, reversible equivalent;
- remove secret reads and use documented environment variables;
- disclose or remove network calls;
- add a confirmation gate and a rollback path;
- pin downloads and verify checksums when a download is unavoidable.

## Command

```bash
python3 skills/sysguard/scripts/audit_skill.py <skill-path>
python3 skills/sysguard/scripts/audit_skill.py <skill-path> --json
python3 skills/sysguard/scripts/audit_skill.py <skill-path> --fail-on critical
```

`--fail-on` sets the exit code to 1 when a finding at or above the given severity exists. The default is to report without failing.
