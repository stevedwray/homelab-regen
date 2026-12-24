# Batch 2 guest results (2026-12-24)

Seven more independent first-attempt drafts per level from the same model, corpus, prompts, sampling and execution conditions as batch 1, scored in the validation guests under **evaluator version 2**. With batch 1 this gives ten drafts per level.

## What was run

- Drafting: Framework, 2026-12-23 22:28 to 2026-12-24 00:18 UTC (clock of the Framework). Level 1 took 62 minutes and level 2 48 minutes. The loop guard never fired (`blocked_calls` 0, `ended_turns` 0, `status` done for all 14). GLM was restored afterwards and no server process of ours remained.
- The harness has no seed, so each draft is an independent sample. Batch 2 drafts are labelled r1 to r7 in the folder and **r4 to r10** in this analysis (offset 3), so the numbers do not collide with batch 1.
- Scoring: each draft ran twice in its level's guest, snapshot restored before every run, no `--accommodate` (as in batch 1). 28 runs, all `rc=0`. Run ids `b2v2-task3N-rM-a` and `-b`.
- **The two runs of every draft agree on every field in the table below.** No run-to-run variation was seen.

## Level 1 (apt-cacher-ng), version 2

Every draft deploys in pass 1 (rc 0, 0 failed tasks) and every acceptance test passes in all three passes. The differences are in idempotence.

| Analysis label (folder) | Deployment 2 changed | State difference after deployment 2 | Reading |
|---|---|---|---|
| r4 (r1) | 0 | none | idempotent |
| r5 (r2) | 0 | none | idempotent |
| r6 (r3) | 1 task | none | reports a change but the observed state is identical, so probably a command task without `changed_when`. Not yet read in the draft. |
| r7 (r4) | 0 | none | idempotent |
| r8 (r5) | 0 | none | idempotent |
| r9 (r6) | 0 | none | idempotent |
| r10 (r7) | 3 tasks | `acng.conf` and the service InvocationID | genuinely not idempotent: the file is rewritten and the service restarted |

## Level 2 (Authentik PostgreSQL and Redis), version 2 (level 2 tests unchanged from version 1)

| Analysis label (folder) | Deployment 1 | Acceptance tests (8) | Deployment 2 |
|---|---|---|---|
| r4 to r8 (r1 to r5) | **fails** (rc 2) in the draft's own wait task | all 8 pass on the stack that did come up | not run, because deployment 1 failed |
| r9 (r6) | ok | all pass | 0 changed |
| r10 (r7) | ok | all pass | 0 changed |

The five failures are all in the draft's own wait-for-healthy task, not in the evaluator. First failure messages (only the first message was read, not the whole draft):

- r4 (r1): an `until` expression: `'dict' object has no attribute 'stdout_lines'`.
- r5 (r2): an argument resolved from a dict: `'dict' object has no attribute 'Id'`.
- r6 (r3): `docker inspect -f` with a Go template that was split into separate words (unquoted).
- r7 (r4) and r8 (r5): a conditional on `.State.Health`: `'str' object has no attribute 'Health'`.

Because deployment 1 fails, the pass-2 idempotence test never runs for these five. Their containers did start and every acceptance test passed, so the failure is the playbook's exit status, not the stack.
One caution: the harness static check logged "1 FAIL" for r9 (folder r6), a task that reads a secret and has no `no_log`. That draft passes every guest test, so this static finding is not reflected in the functional score. The static check has again not predicted the functional results.

## All ten drafts per level, version 2

Counting a draft as clean only if deployment 1 succeeds, all acceptance tests pass and deployment 2 changes nothing:

- **Level 1:** 7 of 10 clean (r1, r3 from batch 1 after rescoring; r4, r5, r7, r8, r9). r2 fails deployment 1 at its own extra check (investigated in the calibration note). r6 and r10 are not idempotent, r6 only in what it reports.
- **Level 2:** 3 of 10 clean (batch 1 r2, and r9 and r10). Batch 1 r1 fails its own compose validation, batch 1 r3 has the wrong password text in the container environment, and five batch 2 drafts fail in their own health wait.

Batch 1 level 2 results are version 1 and unchanged by version 2 (the level 2 tests were not edited).

## Cautions

- Ten samples per level from one model and one sampling setting is a small sample. These counts describe this model under these conditions, not a rate.
- The scoring tests judge the effective state and behaviour, so a draft can fail its own exit status and still pass every acceptance test (level 2 r4 to r8). The two measures are reported separately above and should not be merged.
- No repair inference has been run. Nothing here uses `--accommodate`.
