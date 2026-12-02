# SysGuard

[![skills.sh](https://skills.sh/b/rmsaitam/skill-sysguard)](https://skills.sh/rmsaitam/skill-sysguard)

SysGuard is a cautious, read-only-first system diagnostic and optimization skill for
Windows, macOS, Linux, and FreeBSD. It inspects a machine, explains what it found, and
prepares reversible actions that the user approves one item at a time.

It is packaged for Codex, Claude Code, Antigravity, GitHub Copilot, and Cursor.

## What it does

- Detects the operating system, init system, package manager, firewall, available
  snapshot mechanism, and common system tools.
- Reviews disk, memory, startup services, power settings, applications, drivers,
  printers, network, security posture, and backup readiness.
- Produces a Markdown report and a self-contained HTML report.
- Records every executed action in an append-only JSONL audit log under `~/.sysguard`.
- Supports `report-only` sessions that inspect without changing anything.
- Supports `undo` planning for actions marked reversible.

SysGuard does **not** silently change the machine. Every state-changing action requires
explicit, item-by-item consent, a recovery point where possible, and a documented
undo path.

## Install

### skills.sh

```bash
# Install into the current project after choosing the agents interactively
npx skills add rmsaitam/skill-sysguard

# Install globally into the user home config for every project, skipping prompts
npx skills add rmsaitam/skill-sysguard -g -y

# List the skill without installing it
npx skills add rmsaitam/skill-sysguard --list
```

### Plugin hosts

Install through the manifests in `.claude-plugin/`, `.codex-plugin/`,
`.cursor-plugin/`, `.github/plugin/`, or `.agents/plugins/`.

### Manual install

For a manual install, copy `skills/sysguard/` into your agent's skills directory and
copy `commands/` into its commands directory.

Requirements:

- Python 3.10 or newer.
- Node.js 22.20 or newer for installation through `skills.sh`.
- `pytest` and `pytest-cov` for development only.
- No runtime Python dependencies.

## Commands

| Command | Purpose |
| --- | --- |
| `/sysguard` | Full guided diagnostic with item-by-item consent |
| `/sysguard-report-only` | Inspect and report without changing anything |
| `/sysguard-audit` | Audit a skill or directory for unsafe instructions |
| `/sysguard-undo` | Show reversible actions and append an undo record |
| `/sysguard-disk` | Review disk usage, filesystems, and snapshots |
| `/sysguard-memory` | Review memory, swap, and pressure |
| `/sysguard-initialize` | Review startup services and init configuration |
| `/sysguard-power` | Review power and sleep settings |
| `/sysguard-apps` | Review installed applications and package health |
| `/sysguard-driver` | Review drivers and kernel modules |
| `/sysguard-printer` | Review printers and print queues |
| `/sysguard-network` | Review DNS, interfaces, routes, and connectivity |
| `/sysguard-security` | Review firewall, updates, and exposed services |
| `/sysguard-backup` | Review backup and recovery readiness |

## Safety model

SysGuard follows the Light-Hand Protocol:

1. Start read-only and collect evidence.
2. Classify each finding as `critical`, `important`, or `suggestion`.
3. Mark every action `reversible` or irreversible before asking for consent.
4. Ask for consent per item, never in a batch.
5. Create a snapshot, restore point, or backup before a reversible change.
6. Append the action, undo command, and backup path to the JSONL log.
7. Verify the result and report honestly, including limitations.

Secrets are redacted from logs and reports. Destructive commands such as wiping a
firewall, removing packages, or rebooting require a separately confirmed user action
outside the normal read-only flow.

## State, logs, and reports

SysGuard keeps its state under `~/.sysguard`:

```text
~/.sysguard/
  logs/YYYY-MM-DD.jsonl
  backups/
  reports/YYYY-MM-DD_HHMMSS/sysguard-report.md
  reports/YYYY-MM-DD_HHMMSS/sysguard-report.html
  reports/latest.md
  reports/latest.html
```

Each JSONL entry includes an `SG-YYYYMMDD-NNN` id, UTC timestamp, skill, action,
target, backup path, undo command, `reversible`, and `undone` flags. The log is
append-only; undo is recorded as a new entry.

## Scripts

- `skills/sysguard/scripts/sysguard_log.py` manages the append-only JSONL log,
  undo plans, and undo records.
- `skills/sysguard/scripts/detect_environment.py` performs read-only environment
  detection.
- `skills/sysguard/scripts/audit_skill.py` audits skills and scripts for prompt
  injection, secret access, network calls, and destructive commands.
- `skills/sysguard/scripts/validate_report.py` validates a report against the
  SysGuard report contract.
- `skills/sysguard/scripts/render_report.py` converts a Markdown report to a
  self-contained HTML file.

Examples:

```sh
python3 skills/sysguard/scripts/detect_environment.py --human
python3 skills/sysguard/scripts/sysguard_log.py init
python3 skills/sysguard/scripts/sysguard_log.py list --json
python3 skills/sysguard/scripts/audit_skill.py skills/sysguard --fail-on important
python3 skills/sysguard/scripts/validate_report.py report.md --strict
python3 skills/sysguard/scripts/render_report.py report.md report.html
```

## Development

```sh
make setup
make test
make coverage
make validate
make check
```

`make check` runs branch coverage with a minimum of 80% and validates the plugin
structure, manifests, commands, documentation, and assets.

## License

MIT. See [LICENSE](LICENSE).
