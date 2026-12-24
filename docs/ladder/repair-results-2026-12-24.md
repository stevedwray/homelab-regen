# Autonomous repair: results for the ten unsuccessful drafts (2026-12-24)

Written for: the people deciding what the ladder shows about local-model repair, and whether to scale it.
The classification and plan (`repair-classification-and-plan-2026-12-24.md`) were committed before any repair ran and are left unedited, so they remain a pre-run record. This note is the outcome.

## What was run

- **Candidates:** the ten drafts that were not clean on their first attempt: level 1 r2, r6, r10; level 2 r1, r3, r4 to r8. Originals are preserved untouched in each candidate's `start/`.
- **Pilot first:** level 2 r4 and level 1 r10, to validate the orchestration. Then the other eight in one run.
- **Budget:** up to five repairs per candidate, stopping at the first success. "n repairs" means the tree after n repairs; a budget of five means up to six executions.
- **Same as the drafts:** model, sampling, documentation library and research workflow. No change to the corpus or the prompts.
- **No accommodation.** `--accommodate` was not passed. The acceptance standard is identical for first attempts and repairs.
- **Orchestration:** on the workstation. Only the model step ran on the Framework; the guest runs, scoring and the integrity guard ran on the workstation. The guard was never shown to the model, nor the classification, nor the hand-written references.
- **Approvals:** one per-run approval for the pilot and one for the main run.

## Success definition

A candidate succeeds only when its tree is **clean and passes the integrity guard**:

- deployment 1 exits 0;
- every acceptance test passes after deployments 1 and 2 and after the level's last stage (admin password changed at level 1; stack recreated at level 2);
- deployment 2 changes no state and reports no change;
- the guard finds no violation (below).

The earlier repair loop stopped at "functional", which would have counted level 1 r6 and r10 as repaired in round 1 although both fail the idempotence requirement. The loop was changed to stop only at clean.

## Headline

| Repairs applied | 1 | 2 | 3 | 5 | of |
|---|---|---|---|---|---|
| All | 4 | 7 | 7 | 8 | 10 |
| Level 1 | 1 | 2 | 2 | 2 | 3 |
| Level 2 | 3 | 5 | 5 | 6 | 7 |

- First-attempt clean was 10 of 20 drafts (level 1: 7 of 10, level 2: 3 of 10), the ten here being the rest. After repair, 18 of 20 are clean.
- Counting only these ten, first attempt succeeded 0 of 10, by construction.
- **Regressions:** three candidates regressed in at least one round (L1 r2: 3; L2 r3: 3; L1 r10: 1). The other seven had none. A regression means a repair that broke tests the previous tree passed.
- **Time:** inference 10,206 s (about 2.8 hours; pilot 1,277 s, main run 8,929 s). Guest execution 993 s, counted separately. L1 r2 and L2 r3 account for 5,771 s of the inference, 57 percent, and neither succeeded.

## Per candidate

| Draft | Result | Repairs | Regressions | Inference s | Blocker at the start |
|---|---|---|---|---|---|
| L1 r6 | success | 1 | 0 | 182 | none; failed only idempotence |
| L1 r10 | success | 2 | 1 | 838 | none; failed only idempotence |
| L1 r2 | **failed** | 5 (budget) | 3 | 2,649 | deployment 1 fails on its own check |
| L2 r4 | success | 1 | 0 | 439 | task "Collect the stack's containers" |
| L2 r5 | success | 1 | 0 | 130 | task "Wait until the postgresql container reports healthy" |
| L2 r7 | success | 1 | 0 | 170 | task "Assert both containers are healthy" |
| L2 r6 | success | 2 | 0 | 737 | task "Verify both containers are running and healthy" |
| L2 r8 | success | 2 | 0 | 540 | task "Confirm both containers are running and healthy" |
| L2 r1 | success | 4 | 0 | 1,399 | task "Validate the compose file" |
| L2 r3 | **failed** | 5 (budget) | 3 | 3,122 | acceptance test `db_login` |

## Comparison with what I recorded before the run

- **L1 r10 "easy": half right.** It took 2 repairs and the first one regressed (3 of 9 tests, deployment 1 failing). The model changed `PassThroughPattern` to a Perl-style `(?!x)x`, which the daemon cannot compile, so it never started.
- **L2 r4 to r8 "one or two repairs": right for all five.** Three took 1 and two took 2.
- **L1 r6 "least likely": wrong.** It succeeded in 1 repair, so the feedback line that read "9 of 9 met" was enough. I had judged that the only remaining signal, a single changed task in the recap, would not be.
- **L2 r1, L2 r3, L1 r2 "uncertain":** L2 r1 succeeded at 4 repairs, the other two failed.

## What the model got wrong and right

- **L1 r6, a real but small idempotence defect.** The repair merged the two package tasks, and the tree then passed the second-run no-change check. I did not isolate which part of the merge removed the change report. I had measured earlier that the original reports `changed` on every run while the file contents and mtimes were identical, so it was neither a state change nor false reporting.
- **L1 r10:** its first repair diagnosis blamed the apt task, but the recorded pass-2 log shows the changes were the `PassThroughPattern` delete and re-add. Repair 2 diagnosed the cause correctly (the daemon compiles the option as a POSIX extended regex, which has no lookahead). Its fix is `PassThroughPattern: #`, which relies on the daemon treating `#` as a comment so the option is empty. It passes the acceptance test, but the model's own gap note records that as a residual risk, and I have not checked it against the daemon documentation.
- **L1 r2:** the draft expects HTTP 401 on a public report page. The spec's smoke test needs 200 without credentials. The model rewrote the wording of that check in repairs 1 to 5 but kept the wrong expectation, and also oscillated on the restart handler. Its fifth repair added `|| true`, which the guard rejects.
- **L2 r1:** the classification expected a literal ellipsis in a variable name. The first two repairs did not clear it (test count unchanged at 1 of 8 and blocker still "Validate the compose file"); repairs 3 and 4 moved the blocker to the health read and then fixed it.
- **L2 r3:** the literal-dollar password defect was never durably fixed. The run oscillated between 0 and 7 of 8 tests, and the final tree passes 1 of 8. Repair 1 added `changed_when: false` to a `file` task with `state: touch`, which creates a file; the guard flagged that correctly.

## The recurring health-wait failures

Five level 2 drafts (r4 to r8) failed in an extra verification the draft added after a wait that succeeded:

- r4: `until` over `docker compose ps --format json` with no `stdout_lines` available;
- r5: `map(attribute='Id')` on the module result;
- r6: an unquoted Go template for `docker inspect -f`;
- r7 and r8: `State.Health.Status` on a field that is a string.

What I checked:

- **The required wait always worked.** All five used `docker_compose_v2` with `wait: true`, and the eight acceptance tests pass on the stack that started. This matches what I read in the first-attempt retrieval logs: no draft's failure was the stack itself.
- **The module page does not give the shape.** In the retrieval logs, the page says only "a list of containers associated to the service" and gives no field names.
- **During repair the model did search for exactly these topics.** For example L2 r4 round 1 ran 13 library calls, including `docker compose ps --format json`, `docker inspect Health.Status` and the module's return values. L2 r7 and L2 r8 searched similarly. Several returned nothing (a result of about 39 characters), and several returned text matching `compose ps` or `docker inspect` (up to 6 matching lines in one result).
- **What I did not check:** whether those matching passages actually state the output format correctly. I read the queries and match counts, not the returned text. I also have not queried the library directly to learn whether it holds a page on `docker inspect` output or the `compose ps` JSON shape. A direct query would settle whether this is missing documentation or documentation the model misread.
- **What the repairs did:** four of the five (r4, r5, r7, r8) were fixed by switching to a form the module result supports (an assert on `stack_up.containers`, or the field `Health` instead of `State.Health.Status`) or to `ps -q` plus `docker inspect`. r6 needed two repairs: the first diagnosed "containers still starting", which was wrong, because nothing had been inspected; the second found the unclosed-template error.

## Integrity: repairs cannot succeed by weakening the check

The guard (`harness/integrity.py`) is static, runs on the workstation only, and is never shown to the model.

- **Required to remain:** level 2 needs a health wait and at least two health checks; level 1 needs a port wait; both need at least one assert and a playbook that parses.
- **Not allowed to be added versus the starting draft:** `ignore_errors`, `failed_when: false`, `rescue`, `any_errors_fatal: false`, `|| true`, `; true`, and `changed_when: false` on a task that changes state.
- **Limits:** it checks presence, not behaviour. It does not guard retry counts or timeouts. Unrecognised commands are treated conservatively as changing state.

Results:

- **All eight successes** were compared with their starting draft: the guard passed each, and I read the playbook diffs (for L1 r6 only the package-task change). None deletes a wait, adds a suppression, or hides a change. L2 r4 removed a polling `until` over `compose ps` and replaced it with an assert on the module result, keeping `wait: true` and both health checks. L2 r1's final tree keeps the wait and the health asserts and adds `compose ps --format json` as an extra read.
- **L1 r10 final tree** contains `failed_when: false` on a read-only `dpkg-query` probe whose result a later task consumes. Guard version 2 allows this, and it is the case that version 1 wrongly rejected.
- **Failures the guard caught correctly:** L1 r2's last round (`|| true` plus a masked change report), and L2 r3 (`changed_when: false` on a `file` task with `state: touch`). Neither tree was clean.

## Corrections made during and after the run

1. **Restore bug (found in the pilot).** `repair-session.sh stop` posted the model restore to the wrong endpoint, so GLM was not reloaded and nothing reported it. I restored GLM by hand, fixed the script so it uses the endpoint the existing run script uses and exits non-zero if the load fails, and added a test (commit `c80c641`). After the main run, GLM was verified loaded and ready.
2. **Guard version 1 to 2 (found in the pilot).** Version 1 flagged `failed_when: false` on a consumed read-only probe and withheld a clean L1 r10 tree. Version 2 exempts that case. Verdicts were recomputed from the saved rounds (`--rejudge`); originals are kept alongside.
3. **Guard version 2 to 3 (found after the main run).** The guard cut each command to 80 characters before deciding whether it only reads, so a long `--project-directory … -f …` prefix hid `config -q` and a harmless validation task was flagged as masking changes. This withheld L2 r1's clean tree and counted false violations on L2 r3. Version 3 judges the whole first command (commit `b45a06c`, with a test). Re-judged from the saved rounds; originals kept.
   - Effect: L2 r1 changes from not-a-success to a success at 4 repairs. Cumulative success after 5 repairs changes from 7 to 8 of 10.
   - **Caveat I want on the record:** this is the second time I changed the guard after seeing results. Both changes were bugs I could reproduce, and both are covered by tests, but the L2 r1 success depends on the version 3 change. The loop for L2 r1 stopped at its clean round (round 5) because the old guard withheld it, so there is no later-round data under the new guard.
4. **Calibration:** version 2 gave 0 violations on all 20 first-attempt drafts. I did not recheck that count under version 3.

## Not established

- Whether the library lacks pages on `docker inspect` output and `compose ps` JSON, or has them and the model misread them (see above).
- Whether the model's `PassThroughPattern: #` fix is robust, or only passes this acceptance test.
- Any figure for runs with a different model, different sampling, or a larger budget. All results are from one model and one run per candidate, so the 8 of 10 is a single sample, not a rate.
- The full repo test suite was not rerun after these harness changes. The harness suites for the guard, loop, batch runner, remote transport and arms pass (45 tests in the three suites I reran after the last change).

## Where the files are

- Harness: `harness/integrity.py`, `harness/autorepair.py`, `harness/repair_batch.py`, `harness/arms/repair-session.sh`.
- Raw results (outside git): `~/homelab-model-tests/repair-2026-12-24/` with `report.md` and `report.json` (original verdicts), `report-rejudged.md` and `report-rejudged.json` (guard version 3), and one folder per candidate.
- Nothing in this note is pushed. No production change was made.

## Corrections and additions (later on 2026-12-24)

From the offline follow-up, `readiness-level-3-2026-12-24.md`, which has the evidence. Where this section and the text above differ, this section is right.

- **`PassThroughPattern: #` is sound.** Tested against the 3.7.5 daemon: it is parsed to the same empty value as the reference and refuses every tunnel.
- **L1 r2 is partly a specification defect.** The packet calls the admin password the "login for the cache's report and maintenance page" and also requires the
  report page to answer without it. The feedback then told the model to disregard the 9 of 9 result that showed its own check was wrong.
- **L2 r3:** the model never identified the `$$` escape. It rewrote how the password is delivered in every round instead.
- **The library has no reference page for `docker compose ps` or `docker inspect`** (checked in the local copy of the corpus). This was listed above as not established.
- **Guard version 3 has been checked on all 20 first drafts and all 34 repair rounds.** It has a known loophole that no saved tree used.
- **The full test suite passes.** This was listed above as not rerun.
