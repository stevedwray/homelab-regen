# Level 2 gate: results and corrections (2026-12-18)

Run in CT 921 on pve-test-vm, snapshot `clean-base` restored before every run. No GPU, no production. Runs are in `~/homelab-model-tests/validation/runs/gate-l2-*`; the judgement is `~/homelab-model-tests/ladder/gate-l2-judge.json` (`python3 -m ladder.gates judge 2`).

## Result: level 2 admitted

- **Reference:** passes all 8 tests after deployment 1 and 2 and the persistence test; deployment 2 changes 0 tasks; no state difference. Repeated three more times from a clean snapshot: identical (exit 0, 8 s for deployment 1, 0 changed on deployment 2, every test passing).
- **Controls:** all 12 fail the test they name and nothing else, except one named consequence (below).
- **No test was changed.** Two control expectations and one control were wrong; they were corrected, not the tests.

| Control | Fails (evidence read) |
|---|---|
| bind-mount-data | `volumes` only: the database is a bind mount |
| published-port | `no_published_ports` only: 5432 published on 0.0.0.0 and :: |
| password-in-compose | `secret_files` only: "in the compose file: True" (after redesign, below) |
| env-world-readable | `secret_files` only: `.env` is 644 |
| redis-root | `redis` only: uid/gid 0/0 |
| redis-no-save | `redis` only: save is the default `3600 1 300 100 60 10000` |
| no-restart-policy | `restart_policy` only |
| redis-data-not-volume | `volumes` and `persistence` (redis key lost on recreate, database row kept) |
| no-healthcheck-on-redis | `containers` only: redis health empty |
| wrong-database-user | `db_login` only (password authentication failed); `persistence` is **blocked**, not failed, because it cannot write its sentinel without the login: a named consequence |
| any-password-accepted | `db_wrong_password` only: a wrong password gives `select 1` |
| recreates-every-run | no test fails; deployment 2 reports 1 changed, and the state difference shows the containers recreated (IDs and start times) |

## Corrections (recorded before any model candidate has run)

1. **bind-mount-data expected `persistence` to fail. It does not**: a bind mount does keep data across down and up. The control now names `volumes` only. The test is right: the spec says named volumes.
2. **password-in-compose first changed the password the database was created with**, so it broke `db_login` and left `secret_files` passing: it tested login, not file hygiene. Redesigned to leave the real password in the compose file as a comment; rerun; it fails `secret_files` alone. The first run is kept as `gate-l2-password-in-compose.v1-control-broke-login`.
3. **The judge now reports unrelated failures** (a failure that is neither named nor a declared consequence makes the control not hold), so one failing test can no longer hide another.

## Environmental reliability

Four identical reference runs from clean snapshots, same result each time. This shows the guest, images, compose version (2.26.1) and the tests are stable at this level; it does not show anything about a model.

## Left as it is

The `volumes` test also fails if a third volume exists. A candidate that adds an unused named volume fails it. The spec asks for one named volume per container and says nothing about other volumes, so "exactly two" is the test's own no-extras rule, not a sentence of the spec. It is a candidate-meetable requirement but possibly stricter than the spec; flagged for review before scoring, not changed.

## Update later on 2026-12-18: the exact two-volume rule removed (operator instruction)

The operator asked that the exact count go unless there is an architectural reason. There is none in the spec (one named volume per container; nothing about other volumes). The `volumes`
test now requires only that each container's data directory (`/var/lib/postgresql/data`, `/data`) is a named volume; `persistence` still proves the data survives
the stack being taken down and brought up again. A control that adds a legitimate extra named volume (`extra-legitimate-volume`) must pass everything, and does.

The whole gate was rerun with the changed test (the earlier runs are kept in `runs/gate-l2-archive-before-volume-rule/`): the reference passes every test and the repeat check; 13 of 13 controls hold; none has an unrelated failure.
Result in `~/homelab-model-tests/ladder/gate-l2-judge.json`; the judgement before the change is `gate-l2-judge.before-volume-rule.json`.
