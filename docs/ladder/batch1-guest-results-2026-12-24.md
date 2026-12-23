# Batch 1: six first-attempt drafts run in the guests (2026-12-24)

Written for the operator. This records what happened when the six drafts of the first drafts-only batch were deployed in the validation guests. It is a record of one small run,
not a measurement of the model.

## What was run

- **Drafts:** three each for task 31 (level 1) and task 32 (level 2), written by Qwen3.8-Flash-Next Q4 (arm D, Gufo, corpus 2) on the Framework on 2026-12-19. Each draft was a single
  first-attempt round: no repair rounds, no loop-guard intervention (blocked 0, ended 0 in all six). The Framework's repository copy was commit `765cfc5` (its `SOURCE.txt` says so; the
  `result.json` files record an empty `spec_commit` because that copy had no `.git`).
- **Method:** `validation/run_candidate.py --approved --task 31|32 --tree <draft>/output-1 --id b1-task<NN>-r<R>-<a|b>`, no `--accommodate`. Every run restored the guest's snapshot first
  (CT 924 `clean-l1` for level 1, CT 921 `clean-base` for level 2), with fresh synthetic credentials. Each draft was run twice from the clean snapshot (`a` and `b`): 12 runs in all,
  2026-12-23 20:13 to 20:19 UTC, about 30 seconds each. Evaluator version 1.
- **Where:** pve-test-vm, which is not in `PRODUCTION_NODES`. No GPU, no production access.
- **Evidence:** `~/homelab-model-tests/validation/runs/b1-task{31,32}-r{1,2,3}-{a,b}/` (outside git; synthetic secret values scrubbed) and the driver log
  `~/homelab-model-tests/ladder-batch1-2026-12-19-guest-runs.log`. The drafts are in `~/homelab-model-tests/ladder-batch1-2026-12-19/`.

## Results

The `a` and `b` runs of every draft gave identical test results.

### Level 1 (apt-cacher-ng, nine tests, three deployments)

| Draft | Result |
|---|---|
| `task-31-r1` | 8 of 9 pass after all three deployments. Deployment 2 changed 0 tasks, no state difference. `config` fails: `acng.conf` holds an active `PassThroughPattern:` line (empty value) |
| `task-31-r2` | Deployment 1 failed (rc 2) at the task "The report page requires the admin login without credentials", one of the draft's own extra checks; it has `no_log`, so the reason is not visible. Deployments 2 and 3 did not run. After deployment 1, 8 of 9 pass and `config` fails as for r1 |
| `task-31-r3` | 9 of 9 pass after every deployment, including `rotation`. Deployment 2 changed 0 tasks, no state difference |

The `config` test requires exactly one active `Proxy` line with the spec's value and **no active `PassThroughPattern` line in `acng.conf`**. `no_passthrough` (a CONNECT through the
cache returns 403) passes for all three drafts, so the empty value in r1 and r2 does refuse tunnelling; they fail on the file's contents only. r3 writes the setting to
`zz_debconf.conf` instead of `acng.conf` (its GAPS file says why), so `acng.conf` has no active line and `config` passes.

### Level 2 (PostgreSQL and Redis in compose, eight tests plus the persistence test)

| Draft | Result |
|---|---|
| `task-32-r1` | Failed at the draft's own `docker compose config -q`: "invalid interpolation format for services.postgresql.environment.POSTGRES_PASSWORD". The compose template contains `${AUTHENTIK_POSTG…WORD}`, with a literal ellipsis character inside the variable name. No containers were created; every test fails or is blocked |
| `task-32-r2` | Every test passes, including the persistence test. Deployment 2 changed 0 tasks, no state difference |
| `task-32-r3` | Stack healthy, deployment 2 changed 0 tasks, but `db_login` fails ("password authentication failed for user authentik") and the persistence test is blocked. The compose file is written with `copy: content:` and contains `$${AUTHENTIK_POSTGRES_PASSWORD}`; Compose reads `$$` as a literal `$`, so the database was probably initialised with the literal text as its password. That cause is inferred from reading the draft, not shown by a log |

## How this compares with reading the drafts first

Reading the drafts before running them predicted: r1 (level 2) broken by the ellipsis, r3 (level 2) wrong password, r2 (level 2) clean, r2 (level 1) not idempotent, r3 (level 1) at
risk because of the file it chose. The first three were right. The r2 (level 1) idempotence defect was **not confirmed**: the run failed before a second deployment. The r3 (level 1)
risk did not happen; it passes every test.

## Cautions

- One model, six drafts, two runs each. The `a` and `b` runs are repeats of the same draft, not independent samples. No rate follows from this.
- The harness's own check on 2026-12-19 reported "0 FAIL" and "nothing failed" for all six drafts, including the three that fail here. That check is static and did not predict these results.
- The r2 (level 1) failure is in an extra check the draft added itself; its seven required steps ran and 8 of 9 acceptance tests passed after that deployment.
- Nothing was repaired or rerun with changes. The guests were left in the state of the last run (`task-31-r3-b`, `task-32-r3-b`) and are restored before the next run.

## Addendum (2026-12-24, later the same day): follow-up findings and rescoring

Everything above is evaluator version 1 and stands as recorded. Afterwards: the `PassThroughPattern` rule was recalibrated (evaluator version 2; `calibration-l1.md`, `calibration-plan-and-repair-design-2026-12-24.md`) and the level 1 drafts were rescored.

| Draft | Version 1 (above) | Version 2 |
|---|---|---|
| `task-31-r1` | 8 of 9 (`config` fails) | **9 of 9 on every deployment; deployment 2 changed 0 tasks** (2 runs) |
| `task-31-r2` | deployment 1 fails at its own extra check; 8 of 9 | unchanged: deployment 1 fails at its own extra check; all nine tests pass after it (2 runs) |
| `task-31-r3` | 9 of 9 | 9 of 9, unchanged (2 runs) |

- **r2 follow-up, confirmed:** both failing extra checks assume the report page itself refuses a request without or with a wrong login; the page is public (the specification's smoke test requires it to answer without credentials). On a copy with those two tasks removed, all three deployments ran and deployment 2 **changed 3 tasks and restarted the service** (steps 4b and 4c, then the handler): the idempotence defect predicted from reading is real.
- **r3 (level 2) follow-up, confirmed:** the container's `POSTGRES_PASSWORD` is the literal text `${AUTHENTIK_POSTGRES_PASSWORD}`; over the Docker network that text is accepted and the real password is rejected.
- The level 2 results above are unchanged: the level 2 tests did not change.
