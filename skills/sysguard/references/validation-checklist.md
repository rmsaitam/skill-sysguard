# Validation Checklist

Use this checklist when Python is unavailable or when you need to verify a report manually. The script `skills/sysguard/scripts/validate_report.py` is the source of truth; this checklist mirrors its gates.

## 1. Artifact contract

- [ ] The file starts with `<!-- sysguard:artifact type=report version=1 -->`.
- [ ] The header includes `Status`, `Date`, `Host`, `OS`, `Profile`, `Scope`, `Findings`, `Actions applied`, `Actions reverted`, and `Review language`.
- [ ] `Status` is `Draft`, `Final`, or `Superseded`; it is not an approval verdict.
- [ ] `Date` uses `YYYY-MM-DD`.
- [ ] `Profile` is `server` or `desktop`.
- [ ] `Scope` is `full`, `report-only`, `area`, `audit`, or `undo`.
- [ ] `Findings`, `Actions applied`, and `Actions reverted` are non-negative integers.
- [ ] The `sysguard:environment` marker exists and matches `OS` and `Profile`.
- [ ] The counts marker exists: `<!-- sysguard:counts critical=N important=N suggestion=N -->`.
- [ ] Every required section marker is present once and is not empty: `summary`, `environment`, `findings`, `actions`, `validation`, `evidence`, `assumptions`, `traceability`.
- [ ] No `TODO`, `TBD`, `FIXME`, `[insert ...]`, or `lorem ipsum` placeholder remains.
- [ ] No token, password, private key, or personal data appears in the report.

## 2. Summary and counts

- [ ] The summary states environment, findings, critical findings, important findings, suggestions, and actions applied.
- [ ] Summary numbers match the metadata and the counts marker.
- [ ] `Actions applied` matches the number of findings with status `applied`.
- [ ] The report does not contain `LGTM`, `Ship it`, or an approval verdict.

## 3. Environment and recovery

- [ ] The environment section records the OS, profile, init system, package manager, and privileges.
- [ ] The environment section records the recovery point or states why none was possible.
- [ ] A remote server records the connectivity risk for network or firewall changes.
- [ ] The evidence section records the commands that produced the findings.
- [ ] The report does not claim a command ran when it did not.

## 4. Findings

- [ ] Finding IDs match `SG-NNN`, are unique, and are in increasing order.
- [ ] Every finding marker has `id`, `area`, `severity`, `status`, and `reversible`.
- [ ] `area` is one of `disk`, `memory`, `initialize`, `power`, `apps`, `driver`, `printer`, `network`, `security`, `backup`.
- [ ] `severity` is `critical`, `important`, or `suggestion`.
- [ ] `status` is `open`, `applied`, `skipped`, `failed`, `reverted`, or `needs-validation`.
- [ ] `reversible` is `true` or `false`.
- [ ] Every finding body has `Area`, `Severity`, `Status`, `Reversible`, `Evidence`, `Impact`, `Proposed action`, `Undo command`, `Backup path`, and `Verification`.
- [ ] Marker values match the fields in the finding body.
- [ ] An irreversible finding states the exact loss and the recorded approval.
- [ ] A `report-only` scope has no applied findings and no action log entries.

## 5. Actions and log

- [ ] Every applied finding names its log entry in the actions table.
- [ ] Every applied finding has a `backup_path` or a documented reason for `null`.
- [ ] Every applied finding has an `undo_command` or is marked `reversible: false`.
- [ ] The actions table lists skipped, failed, and reverted items honestly.
- [ ] The report and the JSONL log agree on action IDs.

## 6. Validation and traceability

- [ ] The validation section has at least four checkboxes.
- [ ] The validation section covers environment detection, recovery point, consent, log, and post-change verification.
- [ ] Every finding appears in the traceability table.
- [ ] The report ends with remaining risks and the next safe step, not with an approval.

## 7. Manual commands

```bash
python3 skills/sysguard/scripts/validate_report.py SYSGUARD-REPORT.md
python3 skills/sysguard/scripts/validate_report.py SYSGUARD-REPORT.md --strict
python3 skills/sysguard/scripts/validate_report.py SYSGUARD-REPORT.md --json
python3 skills/sysguard/scripts/validate_report.py SYSGUARD-REPORT.md --min-findings 1
python3 skills/sysguard/scripts/sysguard_log.py undo-plan --date 2026-12-02
python3 skills/sysguard/scripts/detect_environment.py --json
python3 skills/sysguard/scripts/audit_skill.py skills/sysguard --json
```

If the validator cannot run, record the manual result and the reason the script was unavailable.
