# Phase A, stage 1 results: checklist (D) against checklist plus simplicity text (S) (2026-12-27)

Written for the operator. Plan and frozen rules: `phase-a-plan-2026-12-27.md`; configuration 5, evaluator 2, guard 6, verified unchanged after the runs.
36 drafts, each run twice from the clean guest snapshot (72 runs). No draft was remade and no guest run repeated. No draft's two runs disagreed. No count was read before all 72 were done.

## Result

| Clean first drafts | D | S | Rule | Met |
|---|---|---|---|---|
| Level 2 | 3 of 12 | 6 of 12 | S at least 4 more | **no** (3 more) |
| Level 1 | 4 of 6 | 4 of 6 | S at most 1 fewer | yes |

**Stage 2 is not started.** The rule is a screen for a large improvement; not meeting it does not establish that the prompt has no benefit. With no real difference, a gap of 3 or more
in favour of S at level 2 would still appear in about 1 of 5 such experiments (one-sided exact test, 0.20).

## Secondary measures

| Median | L2 D | L2 S | L1 D | L1 S |
|---|---|---|---|---|
| Tasks | 8 | 8 | 11.5 | 11 |
| Checks | 4 | 4 | 3 | 2.5 |
| Code lines | 106 | 98 | 87.5 | 73.5 |
| Reply tokens | 7975 | 7534 | 7339.5 | 5927 |
| Seconds | 441 | 424 | 360 | 310.5 |

Guard as frozen: holds for all 36. Strict reading: 10 of 12 (D) and 11 of 12 (S) at level 2, all 12 at level 1. Transcription errors found by `exact_values.py`: none in 36.

## Why drafts failed

Level 2, first failing task:

| Cause | D | S |
|---|---|---|
| The playbook's own second look at container health is written wrongly | 1, 2, 5, 6, 7, 8, 10, 11 | 2, 6, 11 |
| Another check the draft added is wrong | 12 (treats the password in the resolved Compose output as a leak) | 12 (fails when containers are created) |
| Deployment itself wrong | - | 4 (module needs a Python library the guest lacks), 5 (PostgreSQL gets no superuser password) |

In 12 of the 15 failures (all of the first row, and S 12) the containers were up and passed every acceptance test after deployment 1. The usual mistakes are a guessed field in the Compose module's
answer (`Id`, `State.Health`) and broken quoting of a Docker `--format` template inside Ansible. The specification's smoke test asks for this second look, so S cannot simply leave it out.

Level 1: D 1 and S 4 leave HTTPS pass-through open, D 6 uses two options that exclude each other, S 1 writes the proxy line to another file than the specification names.

## One case near the threshold

S 4 at level 2 stopped because the guest has no Python `requests` library, which the packet does not mention. One more clean S draft would have met rule 1, so it was read closely. Its final check
reads `State.Health.Status` from a field that is plain text, the fault that stopped S 2, S 11 and D 5. By reading, not by a run, it would not have been clean with the library either. The verdict stands.

Raw data, outside git: `~/homelab-model-tests/ladder-phase-a-stage1-2026-12-27/` (`scoring/stage1-analysis.json`) and `~/homelab-model-tests/validation/runs/pa1-*`.
