# Ladder levels 1 and 2: offline build status (2026-12-18)

**Update, 2026-12-19.** Since this was written: the gates for both levels were run on guests on pve-test-vm (CT 921 for level 2, CT 924 for level 1), with no GPU; the documentation
additions were loaded into the production documentation service and embedded, which did use the GPU (`corpus-2-record-2026-12-19.md`). No model has run. The "State" column of the table
below, and the rest of this document, describe 2026-12-18 except where a line says otherwise.

Written for the operator and Astra. Everything here was built and tested offline. **Nothing was run in a guest, nothing used the GPU, nothing touched
pve-test-vm or production.** The only network use was read-only searches of the documentation library (gate 4).

## What now exists

| Part | Where | State |
|---|---|---|
| Spec facts for both levels, in the lab's own predicates | `spec/ladder.pl` (loaded by `spec/load.pl`) | The existing 63 spec, packet and checker tests still pass |
| Task text and common rules | `docs/ladder/` | Written |
| Builder packets, tasks 31 and 32 | `python3 packet.py 31` (also `ladder/build_packet.py`) | About 1.7k tokens each (the Authentik packet is about 12k). Hold only their own level's facts; no test, reference or snapshot name appears in them (tested) |
| Static check | `check.py <dir> 31`, `ladder/static.py` | Checks: playbook present and parses, no `ansible.cfg` or plugin folders, only environment names from the table, no literal address, no_log on any task that reads a secret (also through a variable), `ansible-playbook --syntax-check`. Notes: `ignore_errors`, `failed_when: false`, pulls |
| Acceptance tests | `ladder/accept_l1.py` (9), `accept_l2.py` (8 + the destructive persistence test) | Run only in the guest; behaviour only; results pass, fail or blocked |
| Tests of the tests | `ladder/test_accept_l1.py`, `test_accept_l2.py` | A simulated guest passes every test; 16 seeded defects at level 1 and 20 at level 2 each fail the test that names them; a refused connection never counts as a rejected login |
| Guest runner | `ladder/guest_level.py`, `run_candidate.py --task 31\|32` | Level 1: pass 1, pass 2, pass 3 with a changed admin password. Level 2: pass 1, pass 2, then the persistence test. **Run on the real guests for both gates, 2026-12-18** (CT 924 for level 1, CT 921 for level 2; the snapshot restored before every run). No model candidate has been run through it |
| Synthetic environment | `ladder/synthetic.py` | Random credentials from `ladder_env/4`; tested |
| Diagnostics and repair loop | `validation/feedback.py`, `harness/autorepair.py --task` | Level wording and labels; `functional` needs the last stage too; tested; the lab task's output is unchanged (tested) |
| Reference implementations | `ladder/reference/l1`, `l2` | Written by hand, outside every model workspace; pass the static check; **run 2026-12-18**: both pass every test on their real guest, and the repeat runs were identical (gate 1) |
| Seeded-defect controls | `ladder/controls/*.json`, `ladder/controls.py` | 11 at level 1 (13 since 2026-12-24, evaluator version 2: `passthrough-default` and the legitimate `empty-directive-in-override-file` were added), 12 at level 2 (13 since 2026-12-19: `extra-legitimate-volume` was added with the volume rule change and must pass everything); each applies exactly once to the reference; every test has a control that should fail it |
| Gate runner | `ladder/gates.py` | `judge` is tested; `run` refuses without `--approved` |
| Research checklists (arm D method) | `harness/arms/research-l1.md`, `research-l2.md`; `arms/run.sh` takes `TASK` and `CHECKLIST` | Written; arms A, E, F, G are refused for ladder tasks |
| Offline package source for level 1 | `ladder/stage_l1_repo.sh` | **Run 2026-12-18:** built on a temporary staging guest (since destroyed): 6 packages, each matching the signed Packages index; archive sha256 `9df41b1c5040f846c3b2abd212d086992c42cdf7d3b70ed69091c0fe0df09a7d`. Installed on the level 1 guest, CT 924 (snapshot `clean-l1`). Evidence: `~/homelab-model-tests/ladder/offline-apt-l1/EVIDENCE.txt` |
| Documentation coverage | `ladder/doc_coverage.py`; result in `~/homelab-model-tests/ladder/doc-coverage.json` (before the load) and `doc-coverage-after-load-2026-12-19.json` (after) | Run twice; see Gate 4 below |

## Gate status

| Gate | Level 1 | Level 2 |
|---|---|---|
| 1. The reference passes every test on both passes | **Holds (real guest, CT 924, 2026-12-18):** all 9 tests after both deployments and `rotation` after pass 3; pass 2 changed 0 tasks; no state difference. 3 more runs from a clean snapshot identical | **Holds (real guest, CT 921, 2026-12-18):** all 8 tests after both deployments and the persistence test; deployment 2 changed 0 tasks; no state difference. 3 more runs identical. Rerun after the volume rule change, same result |
| 2. Every seeded defect fails the test it names | **Holds (real guest; rerun 2026-12-24 under evaluator version 2, 13 of 13):** 11 of 11 controls fail the tests they name with no unrelated failures; three declared consequences (`no-login`, `wrong-password-accepted`, `no-restart-on-change`) | **Holds (real guest):** 13 of 13 controls, none with an unrelated failure; one declared consequence (`wrong-database-user` blocks `persistence`). 13 includes `extra-legitimate-volume`, which must pass everything and does |
| 3. The packet comes from the spec and passes its static check | Holds | Holds |
| 4. The documentation library answers the level's needs | **Closed 2026-12-19: 10 of 11** (was 3 of 11) | **Closed 2026-12-19: 11 of 11** (was 8 of 11) |

Gates 1, 2 and 4 are updated in this table (gate 3 is unchanged). Gates 1 and 2 were written on 2026-12-18 as "not run"; they have since been run on the real guests, with the results and the corrections found
(test and control defects; no model has run) in `calibration-l1.md` and `calibration-l2.md`. The rest of this document still describes the offline build as it stood on 2026-12-18.

### Gate 4: closed on 2026-12-19 (it was a documentation gap at level 1)

**Update, 2026-12-19.** Option 1 below was taken, with your approval: 38 pages were added to the library and embedded, and the coverage check was rerun against the live service
(`ladder/doc_coverage.py`, result `~/homelab-model-tests/ladder/doc-coverage-after-load-2026-12-19.json`). Level 1 finds 10 of 11 needs and level 2 finds 11 of 11, which meets the
aim of at least 10 of 11 for each. Still missing at level 1: "admin login" (`AdminAuth`); "upstream proxy" is found only at rank 4. Authentik task 9's rankings did not change. The counts,
hashes, checks and rollback are in `corpus-2-record-2026-12-19.md`; every run from here on is corpus 2. Closed means the passages are retrievable, not that a model uses them well.

What follows is the finding as it stood on 2026-12-18, kept as written.

The library has no apt-cacher-ng documentation at all. Searches for its configuration file, `AdminAuth`, `Proxy`, `PassThroughPattern`, `CacheDir`
and the report page returned unrelated pages from other products (0 of 6). The Ansible module pages for `lineinfile` and `wait_for` are also absent
(the library holds the Ansible documentation site, not the module reference); `systemd`, handlers and `no_log` are found. At level 2 the
Compose, Redis, `docker_compose_v2` and persistence needs are found; the PostgreSQL image's environment variables, `PGDATA` and `pg_isready` are not (3 of 11 missing).

This is a documentation gap, not a model limitation, and the proposal says to report it before scoring. The corpus must stay unchanged for this work, so I have not touched it.
Options, in order of how much they preserve the experiment:

1. **Add the apt-cacher-ng manual (and the Ansible `lineinfile` and `wait_for` module pages, the PostgreSQL image page) to the library**, then rerun `ladder/doc_coverage.py`. Level 1 then measures documentation use as intended. Your decision: the corpus is yours.
2. **Run level 1 as stated, as a "no documentation for this component" condition.** The model works from its own knowledge; results are labelled that way and cannot be compared with documented runs. Useful as a control, weak as the first data point.
3. **Replace level 1 with a native systemd service the library does document.** `step-ca` is documented (component `step-ca-and-step-cli`) but is much harder than a package cache (initialisation, provisioner, TLS), so it would not be level 1. Squid is not in the library either.

## What the first guest run will probably change (stated now, so a change is not mistaken for tuning to a candidate)

These are things I could not check offline. Each is the arbiter-in-the-guest kind: the reference run decides, the change is made for every
candidate, and it is recorded in `docs/ladder/calibration-l1.md` / `calibration-l2.md` before any model candidate runs.

- **Level 1, the maintenance action.** I expect `/acng-report.html` to be served without a login (the lab's own smoke test says so) and a maintenance
  action such as `?doCount=Count+Data` to need the admin login. The action name is a belief from memory of the program; if it is wrong the `admin_login` test changes its URL, not its rule.
- **Level 1, HTTPS pass-through.** The test sends a CONNECT through the cache to a host name that cannot resolve and requires the cache to refuse it with 403. If the packaged default
  already refuses, the reference needs no line; if the reference's "remove the line" is not enough, the reference changes. The test's rule stays: a tunnel is refused.
- **Level 1, restart accounting.** The test can show that the service restarted (a new invocation) but not that it restarted exactly once; the task text and test say "restarted".
- **Level 2, the database client.** The tests reach the database from a second container on the stack's network, because the image trusts connections from inside its own container. This
  needs the `postgres:16-alpine` image on the guest (it is).
- **Level 2, `docker compose up --wait`** is used by the persistence test; the guest's compose version (2.26.1) supports it.

## To run the gates (the plan of 2026-12-18, with its status on 2026-12-19; each step needed your approval)

1. Level 2 first (nothing to stage): `python3 -m ladder.gates run 2 --approved`, then `python3 -m ladder.gates judge 2`. 13 guest runs (the reference and 12 controls) of 1 to 3 minutes each.
   **Done 2026-12-18**, and rerun after the volume rule change (the reference and 13 controls); see `calibration-l2.md`.
2. Level 1: build the offline package source on a temporary staging guest (`ladder/stage_l1_repo.sh build`), install it into CT 921 and snapshot `clean-l1` (`install`), then `python3 -m ladder.gates run 1 --approved` (12 runs: the reference and 11 controls) and `judge 1`.
   **Done 2026-12-18, with one change:** level 1 has its own guest, CT 924, with the snapshot `clean-l1`, and not a second snapshot on CT 921, because Proxmox refuses to roll back to a snapshot that is not the most recent one. See `calibration-l1.md`.
3. Resolve gate 4 for level 1 (above). **Done 2026-12-19.**
4. Only then the scored batch: three drafts of each level with `TASK=31|32 ARMS=D CHECKLIST=... REPEATS=3 harness/arms/run.sh <absolute results folder>`, followed by `harness/autorepair.py --task N` on each draft.
   **First-attempt drafts done (batch 1 on 2026-12-19, batch 2 on 2026-12-23 to 24, ten per level); repair rounds not started and not approved.** See "Scored drafts so far" below.

## Scored drafts so far (updated 2026-12-24)

Ten first-attempt drafts per level from one model (Flash-Next Q4 on Gufo, arm D, corpus 2, Claude Code with the loop guard), in two batches: batch 1 is r1 to r3 and batch 2 is r4 to r10 (its folders are r1 to r7). Each was run twice in its guest and the two runs agreed every time. No repair inference has been run and nothing used `--accommodate`. Level 1 is scored under evaluator version 2 (the PassThroughPattern recalibration; version 1 results stay on record); level 2 is unchanged.

| | Level 1 (apt-cacher-ng) | Level 2 (Authentik PostgreSQL and Redis) |
|---|---|---|
| Clean (deploys, every test passes, deployment 2 changes nothing) | 7 of 10: r1, r3, r4, r5, r7, r8, r9 | 3 of 10: r2, r9, r10 |
| Deployment 1 fails | 1: r2, at its own extra check (it expects a login on a public page) | 6: r1 (its own `docker compose config -q`), and r4 to r8 (its own wait-for-healthy task) |
| Deploys and is not idempotent | 2: r6 (reports a change, state identical), r10 (rewrites `acng.conf`, restarts the service) | none seen |
| Deploys but a functional test fails | none | 1: r3 (the container password is the literal `${AUTHENTIK_POSTGRES_PASSWORD}`) |

- The harness's static check reported "0 FAIL" for all six batch 1 drafts and for 13 of the 14 batch 2 drafts, including drafts that failed in the guest. It did not predict the guest result.
- The loop guard never intervened (`blocked_calls` 0, `ended_turns` 0 in all 20 `result.json` files), so the concern below about the guard on short tasks has its answer for this model: no intervention at 5 to 7 minutes per draft.
- Level 2 drafts r4 to r8 pass all eight acceptance tests on the stack they started, so their failure is the playbook's exit status, not the deployed state. The two measures are reported separately.
- Ten samples from one model is a small sample. The counts describe this model under these conditions, not a rate.

Detail and the guest run ids: `batch1-guest-results-2026-12-24.md`, `batch2-guest-results-2026-12-24.md`, and the PassThroughPattern, r2 and r3 investigations in `calibration-plan-and-repair-design-2026-12-24.md`. The workstation-based repair route is prepared in code and not run (the open decisions are listed in that note).

## Effort

The offline build of both levels took one working session, well under the 9 to 12 hours estimated for them, because the second level reused the first's machinery and the
packets are small. (I do not time my work, so this is not a measurement.) Level 3 and above will not be this cheap: the guest runner and tests were written once for a pair of levels with simple state.

## Concerns

- **Level 1 may test knowledge, not research.** With no apt-cacher-ng documentation in the library, a pass at level 1 says nothing about retrieval. Decide gate 4 before reading anything into level 1. (Gate 4 is now closed: apt-cacher-ng documentation is in the library, except the `AdminAuth` need noted above.)
- **The packets are small (about 1.7k tokens).** A draft will take a fraction of the Authentik drafts' 26 to 30 minutes, and the loop guard's thresholds were tuned on long sessions. I have not
  changed them; the first batch should record whether the guard intervenes on short tasks.
  **Answered 2026-12-24:** it did not intervene in any of the 20 drafts.
- **Level 2's persistence test is destructive**, so it runs last and its result is a separate stage (`acceptance_final`). It uses the candidate's own compose file to take the stack down and up, so a candidate that did not use compose fails it, which is intended.
- **A candidate can satisfy level 2 with a bind mount to a different directory by mistake of the test, not the candidate**: the `volumes` test requires named volumes (the spec says so). A bind mount is a defect of the specification's sentence "data in a named volume", and is judged as one.
