# Integrity guard version 7, and every saved tree judged again (2026-12-29)

Written for the operator. Nothing was run on a guest or a GPU.

**One verdict changes: phase E, Q 10, from refused to accepted.** Its two guest runs were clean, so it is a clean first draft. Every other published count stands.

| Set | Trees | Hold under guard 6 | Hold under guard 7 |
|---|---|---|---|
| First drafts, compared with themselves (official) | 102 | 101 | 102 |
| First drafts, compared with an empty tree (strict, secondary) | 102 | 92 | 93 |
| Repair rounds | 158 | 142 | 143 |

The changed repair round is Q 10 again: its unchanged first draft, which the repair loop refused before any repair.

## What changed

`!unsafe` and `!vault` are Ansible's own tags. Plain YAML reading refuses a whole file for one of them, so guard 6 saw a playbook without tasks. `ansible_yaml.py` now reads these tags, and no others, for the guard,
the complexity counts (version 2), the exact values (version 2), the static checks and the checker. No rule of the guard changed. Of all saved trees only Q 10 uses such a tag, and with guard 7 no saved file fails to parse.

## Looked at and left alone

Two repaired drafts pass every test and are still refused. Both refusals stand:

- **Phase A, S 5:** changes the owner of volumes in a script and reports "no change". Rightly refused.
- **Phase E, Q 4, second round:** a shell script with `grep`, `sed`, `stat` and a variable assignment. By reading, it changes nothing, so this is probably a false alarm. The guard refuses what it does not recognise.
  Loosening that rule is a separate change and should not be made because of one draft in a comparison.

Data, outside git: `rejudge-guard7-all-trees.json` (both versions) and `judge_all.py` in `~/homelab-model-tests/ladder-phase-e-stage1-2026-12-28/`.
