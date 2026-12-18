# Autonomous behavioural repair: readiness report (2026-12-18)

Status: offline preparation done and both dry runs done (section 8). Nothing has run on the GPU. Awaiting the approvals and decisions in section 6 for the scored experiment.

## 1. Harness and validation changes

| Change | Where | Tests |
|---|---|---|
| Negative LDAP test needs LDAP result 49 and "invalid credentials"; refused connection (255), TLS error, timeout, bare 49 do not count; evaluator version 2 recorded in each run result | `validation/acceptance.py`, `guest_run.py` | 6 new regression tests incl. D6's bypass (`test_acceptance.py`), suite 15 tests |
| Scan for tasks that accept an HTTP error as success | `validation/scan_error_acceptance.py` | `test_scan_error_acceptance.py`; run on the six originals (`docs/evaluator-versions-and-classification.md`) |
| Environment accommodations applied by the runner to the run's copy, recorded apart (`pull: always` → `never`) | `validation/accommodate.py`, `run_candidate.py --accommodate` | `test_accommodate.py` |
| Synthetic secret values scrubbed from every pulled log and result | `run_candidate.scrub` | `test_scrub.py` |
| Diagnostics builder: plain requirement wording, no test source, no evaluator hints, evidence hides what the test expects, secret-looking lines dropped, retry loops collapsed | `validation/feedback.py` | in `test_autorepair.py` |
| Repair loop: execute → diagnose → repair, budget, resume, best-tree kept, regressions, three kinds of repeatability reported separately, isolation check, suppression markers | `harness/autorepair.py` | `harness/test_autorepair.py` (13 tests, fake guest and fake model) |
| Evaluator versions and failure classes | `docs/evaluator-versions-and-classification.md` | – |

Results: `validation/` suite 19 tests OK; `harness/` suite 57 tests OK (includes the 13 `test_autorepair` tests and the existing sandbox
tests); top-level `python3 -m unittest discover -s . -p "test_*.py"` 90 tests OK. Historical acceptance results are untouched: of 176 recorded acceptance files, all 28 `ldap_operator` passes had exit 49,
so version 2 changes no earlier pass; D6 still fails it.

Not yet exercised against the real thing: `real_executor` (guest) and `make_model_repairer` (Claude Code in the sandbox against
Gufo) are written and import-checked but have not run. Section 6 lists the two dry runs that would exercise them.

## 2. Estimated time for up to 30 repair rounds

| Part | Basis | Estimate |
|---|---|---|
| Model repair rounds | 30 × 15–30 min. Earlier repairs without a library: mean 13.5 min (3–32, n = 31). Drafts with the library: 21–37 min (arm D mean 26.4, arm G 30.5). A repair reads more but writes less than a draft. | 7.5–15 h |
| Guest executions | 36 (30 repairs + 6 final) × 2–6 min. A failed first deployment is 1–3 min; a full two-pass run is about 5 min. Serial: one guest, and the next repair waits for it. | 1.2–3.6 h |
| Setup | unload GLM, serve Flash-Next on Gufo, restore GLM | ~0.2 h |
| **Total wall time** | worst case if every candidate uses its whole budget | **about 9–19 h** |

Candidates that succeed early stop early. Context fits: the packet is about 12k tokens and each candidate about 18–22k, so a
fresh session starts near 35k of the 131k window; earlier drafts used 68–84k tokens in total.

## 3. Execution diagnostics and context

- Each round is a **fresh Claude Code session**. It is given: `PACKET.md`, the current files in `output/task-09/`, `FEEDBACK.md`
  (diagnostics of the last execution), `HISTORY.md` (written by the harness, not the model: per earlier round, the first blocking
  failure, requirements met after each deployment, files and line counts changed), and the vendor-only documentation library.
  The model's own `GAPS.md` in the output folder carries its notes forward.
- `FEEDBACK.md` holds: Ansible exit codes and recap; the log around the first failing task (about 20 lines, noise, ANSI codes and
  secret-looking lines removed); each failed or blocked requirement in plain wording with the recorded evidence; whether the
  application state changed between deployments; the last 40 container-log lines with repeats collapsed.
- It does **not** hold: test source, the scan of accepted 400s, patch records, other candidates' results, or the evaluator's
  expected values (`expected` and `embedded_password` evidence keys are dropped).
- When the first deployment fails, the acceptance list is one line ("not listed one by one"): the checks only see an unfinished
  application and would drown the real failure.

## 4. Isolation and candidate preservation

- The model runs in the existing bubblewrap sandbox: no network, only the workspace, its home and the model socket; `.git` read-only.
  The workspace is built fresh each round from `packet.py`, the current tree and the two feedback files. `check_isolation` fails the
  round before the model starts if the workspace holds any of: `PATCHES.md`, `acceptance.py`, `calibration`, `validation`,
  `standins`, `run_candidate.py`, `guest_run.py`, `feedback.py`, `synthetic_env.py`, `accommodate.py`.
- The evaluator, runner, scan and accommodations live outside the workspace and are never writable by the model. The guest sees the
  candidate's copy only; the guest has no route to production or the lab (zone `tvval`, no gateway, forwarding off).
- The original candidates are copied, never written. Every round keeps `input/`, `output/`, `feedback.md`, `change.diff`,
  `round.json` and the guest evidence; `best/` holds the best tree seen; `summary.json` says whether the final tree is worse than the best.
- The model never sees synthetic secrets (scrubbed) but would see the guest's synthetic addresses (10.99.0.x) in logs; a repair that
  hardcodes one is counted by the suppression scan.

## 5. Measurement

Automated per round: first blocking failure; requirements met after each deployment; previously passing now broken; files and
lines changed; documentation searches; request and token counts; execution and inference time; guard interventions; suppression
markers (added `ignore_errors`, `failed_when: false`, newly accepted 4xx status, removed verification, hardcoded guest address);
functional correctness, state repeatability (state difference empty) and operational repeatability (changed tasks in pass 2 = 0),
reported separately.

Needs a person's reading, done after the rounds with the evidence cited, never by the model: distinct root causes corrected,
retrieved documentation applied, new defects introduced, and the cause class of each unsuccessful repair (your list). I will do the
first reading; each class is recorded with the diff or log lines it rests on, for spot checks.

## 6. Outstanding approvals and decisions

Approvals needed (existing rules apply: GPU use and infrastructure operations are approved by the operator):
1. **Guest executions** in CT 921 on pve-test-vm: 36 runs of the six original candidates and their model-repaired versions, with the accommodation applied to the run's copy. The guest is isolated; no production.
2. **GPU**: unload GLM, serve Flash-Next Q4 on Gufo for the whole experiment (about 9–19 h), restore GLM at the end. No other model loads meanwhile.
3. **Two dry runs first, no GPU**: (a) `autorepair.py` with the stand-in model server against one candidate and the real guest (exercises the sandbox, the documentation proxy and the guest path end to end); (b) one execution of an original candidate through the new runner with `--accommodate`, to confirm the accommodation and the scrub on a real run.
4. Documentation library: read-only use of the existing vendor corpus; nothing changes.

Decisions I need from you (these change the outcome):
1. **Which checklist.** "Structured checklist" could be the hand-written one (arm D) or the one derived from the spec (arm G). The evidence favours the hand-written one for API correctness (5.1% against 10.5% wrong calls). I would use that and note it.
2. **Budget policy** (see 7.1).
3. **Order and repeats.** One run per candidate, as specified. Sampling is at temperature 0.7, so one run is exploratory.

## 7. Methodological concerns and recommended changes

1. **Five rounds is probably too few to show convergence.** Patch-and-continue needed 18–21 patches for F1, D2, G2 and G4 (D6 10, F5 14 and stuck), each exposed one at a time because Ansible stops at the first failing task. A model must fix about four defects a round to finish in five. Expect budget exhaustion; it would then measure only how fast the model fixes what it is shown. **Recommendation:** keep 5 as the primary, pre-registered result, and add a pre-declared extension for candidates still improving (score rose in the last 3 rounds), to 15, reported separately. Same rounds, no extra analysis choices afterwards. An extension would add up to 60 rounds (about 15–30 h).
2. **Some defects give no error at all** (accepted 400s left four objects missing while both passes reported rc 0). The only signal the model gets is a failed acceptance requirement. That is by design; it tests whether the model reads it. Worth saying in the report.
3. **Defects that appear only in pass 2** (G2's embedded outpost): pass 2 runs only after pass 1 succeeds, so these appear late and the budget may end first.
4. **The scan, the schema verifier and richer facts must stay out of the scored runs**, as you set out; the loop is built so they cannot reach the model.
5. **One run per candidate gives no variance.** Fine for a first look; do not rank anything from it.
6. **Environment accommodation is a runner transform**, so the model neither sees nor repairs `pull: always`. The transform is recorded per run. If other guest limitations appear they become new rules with a version, not model repairs.
7. **The evaluator is frozen at version 2 before the first scored round.** Any later test change is a new version and the affected rounds are rerun under it.
8. **Regression test of the evaluator on D6 was offline** (a fake `ldapsearch` returning D6's recorded exit 0). D6's real behaviour is recorded in runs D6-r2 and earlier; no new guest run was made.

## 8. Dry runs (2026-12-18, approved; no GPU, guest CT 921 only)

**(b) An original candidate through the new runner.** D6 as written, `--accommodate` (run `dry-D6`). The accommodation was applied to
the run's copy and recorded (`pull: always` → `pull: never`, line 341 of the playbook); the original is unchanged. D6 got past the
step it used to stop at and failed at "Start the stack". Evaluator version 2 was recorded. The scrub touched no files: D6's tasks use
`no_log`, so no secret reached a log. Checked separately against a real synthetic environment: every secret value is removed.

**(a) The loop with a stand-in model against F1, budget 1** (`validation/dry-runs/dry-F1`, runs `dry-F1-R01`, `dry-F1-R02`).
Round 1 executed F1 in the guest (118 s) and built the diagnostics; a real Claude Code session ran in the sandbox against the
stand-in server, with the documentation proxy attached; the new tree, diff (it replaced GAPS.md, as the stand-in is built to),
metrics and suppression markers were captured; round 2 executed the new tree and the loop stopped at the budget. Total about 4 minutes.

Defects found by the dry runs, both fixed before any scored run:
1. The isolation check compared forbidden names against absolute paths, and the run folders sit under a folder named `validation`, so every file matched and the round was refused. It now checks names inside the workspace only. A regression test covers it.
2. "First blocking failure" read "task not named" for failures the runner does not name. It now reads the task from the Ansible log (checked on `dry-F1-R02`: "Start the stack").

Not exercised, because a stand-in cannot: the model's use of the documentation library (the proxy was attached; the stand-in makes no searches, so `doc_calls` was 0), Gufo, and the real repair quality. `harness/` suite after the fixes: 15 `test_autorepair` tests OK.
