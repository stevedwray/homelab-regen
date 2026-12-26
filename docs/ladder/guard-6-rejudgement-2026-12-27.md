# Integrity guard version 6, and every saved tree judged again (2026-12-27)

Written for the operator. Nothing was run on a guest or a GPU.

**No verdict changes, and no violation.** Every count published under guard 5 stands: `guard-5-rejudgement-2026-12-25.md`, where both level 3 figures (guard 4 and guard 5) are kept.

| Set | Trees | Hold under guard 5 | Hold under guard 6 |
|---|---|---|---|
| First drafts, compared with themselves (official) | 30 | 30 | 30 |
| First drafts, compared with an empty tree (strict, secondary) | 30 | 29 | 29 |
| Repair rounds | 55 | 51 | 51 |

The strict reading still flags L3 r1 only. On it, level 3 would have 3 clean first drafts instead of 4.

## What changed

Up to version 5 every `docker exec` counted as a read, so `docker exec x touch /file` with `changed_when: false` passed. Now the command inside the container is judged.

| Accepted as a read | Refused (tested) |
|---|---|
| `pg_isready`, `cat`, `test` and the other plain reads the guard already knew | anything it does not recognise, `docker exec -d`, a bare shell |
| `redis-cli` with `ping`, `info`, `get`, `config get` and a few more | `redis-cli flushall`, `config set` |
| `psql -c` with one plain `select` | any other statement, `select … into`, two statements, a function call other than `version()`, `psql -f` |
| `sh -c '…'` when every command in it reads | the same with one that writes, or output sent to a file |

- `docker compose exec` is judged the same way. Before, it was always refused, so this accepts honest health checks that version 5 would have flagged. No saved tree has one.
- The strict first-draft reading now has a function of its own, `integrity.check_first_draft`.

## Still open in the guard

- **Every `curl` counts as a read**, also one that posts or writes a file. No saved draft or repair round has such a `curl`. Left alone because it is not part of the approved change.
- One saved draft uses `docker exec` (L3 r7, a `touch`). It reports the change openly, so it is no violation.

## Files

Outside git, beside the older ones, which are unchanged (checked by hash): `report-rejudged-guard6.{md,json}` in `~/homelab-model-tests/repair-2026-12-24/` and `repair-2026-12-25/`, and both verdicts on every tree in
`repair-2026-12-25/rejudge-guard6-all-trees.json`.
