# Phase E design: documentation (draft for review, 2026-12-28)

Written for the operator. **Approved as a design on 28 December 2026, with the offline preparation; no GPU or guest work is approved.** The rules that count are in `phase-e-plan-2026-12-28.md`. Phase A is closed: arm D (documentation library, instruction, the level's checklist) stays the baseline.

## What the phase A drafts show

15 of the 24 level 2 first drafts failed. In 12 of them the stack ran and passed every acceptance test. Read from the drafts and their logs:

| What went wrong | Drafts | Would better documentation reach it? |
|---|---|---|
| Guessed what the Compose module returns (`Id`, `State.Health.Status`, or treated each container as a name) | D 2, 5, 8, 11; S 2, 6, 11 (**7**) | Yes: the true fields are `ID`, `State` (plain text) and `Health` |
| Wrote a Docker `--format` template wrongly, mostly its double braces inside Ansible | D 1, 6, 7, 10 (**4**) | Partly: Ansible's page on raw strings is in the library and ranks first when asked for, but no draft asked |
| Something else | D 12; S 4, 5, 12 (**4**) | No |

**We cut the answer out of the library ourselves.** `ladder/docs_prep.py` turns Ansible's own module documentation into pages, and keeps only the first level of "Return values". For
`docker_compose_v2` the source describes 31 fields inside `actions`, `containers` and `images`; our page says only "a list of containers associated to the service". 23 of the 24 drafts opened that page
in full, and none ever saw the list of fields. (The page's example does compare `State` with plain text and uses `Service`; `Health` and `ID` appear nowhere.) `ansible.builtin.stat` lost 44 fields the same way, and 18 other pages lost their sample values. The repair plan of 24 December
noticed that the page does not describe the fields; that our own converter dropped them is new.

## Question and arms

Three arms, interleaved in one batch, each one step from the one before:

| Arm | Documentation | Checklist |
|---|---|---|
| D (control) | as now | as now |
| R | the 20 affected module pages with their full return values: fields, types, samples | as now |
| Q | as R | one more item |

The extra item in Q, the same at every level:

> Results that a later task reads: the exact names and types of the fields the module or command returns, from the "Return values" part of its page, and how to write literal double braces in a playbook.

- **R against D** tests the pages, **Q against R** tests the retrieval guidance. Each is one change.
- **Q's wording comes from failures seen at level 2.** They are the drafts' own checks, not our acceptance tests, but level 2 alone cannot prove Q. That needs level 3 and later the unseen tasks.
- **Embedded references wait.** Putting the fields straight into the task is the roadmap's third variable. It is only worth a run if R and Q are found but not used.

## How R and Q get their pages without touching the shared library

The harness already sits between the model and the library (`harness/docsproxy.py`). For R and Q it would hand over the corrected page when the model opens it, and the corrected text when a search returns
that page's "Return values" part. D gets the library as it is. So all arms can run in one batch, and production does not change.

Limit: the search ranking stays that of the old text, so a search for a field name still will not find the page. R is therefore a slightly weak version of a corrected library. As 23 of 24 drafts open the
page anyway, this should matter little at level 2 and more at level 3 (6 of 10 opened it).

## Stages, measures and rule

| Stage | Drafts | GPU, drafts | Guest runs |
|---|---|---|---|
| 1 Screening | 12 per arm at level 2 (36) | about 5 h | 72 |
| 1 Repairs, up to two for each failed draft | as needed | about 3 to 5 h | as needed |
| 2 Confirmation: D against one arm | 8 more each at level 2, 10 at level 3, 6 at level 1 (48) | about 6.5 h | 96 |

Measures as in phase A: clean first drafts decide; clean after two repairs comes second; strict integrity, transcription errors and complexity are reported. New and secondary: how each failure came about (the table above), and
whether the draft opened the page and used the right fields. The rules for remaking drafts, timing races and not looking early stay the same.

**Rule after stage 1.** The candidate is Q if it has at least 2 more clean first drafts than R, otherwise R. Go to stage 2 if the candidate has at least 4 more than D. Not meeting it does not show there is no benefit.

| True clean rate D / R / Q | Goes to stage 2 | with Q as candidate |
|---|---|---|
| 30 / 30 / 30 % (no gain) | 10 % | 4 % |
| 30 / 60 / 60 % (the pages help) | 67 % | 21 % |
| 30 / 60 / 90 % (both help) | 96 % | 84 % |
| 30 / 30 / 60 % (only the checklist helps) | 52 % | 49 % |

Level 1 has no arm in stage 1: its drafts never opened the Compose page, so it can only show harm, and stage 2 checks that.

## What does not wait for the result

The pages are wrong whatever the experiment says. I propose correcting `docs_prep.py` now and loading the corrected pages into the shared library after stage 2, as corpus 3 with its own approval, so that the control stays valid until then.

## Not covered

- The library has no reference page for `docker compose ps` or `docker inspect`. Seven of the 24 drafts searched for one of them. Adding pages is a second change, kept for later if R and Q leave those failures.
- Level 1's proxy pass-through mistakes and level 3's certificate reload: the right text was in the library. The level 3 drafts were shown it and misapplied it, which is phase D's question (thinking).

## Before stage 1, offline

1. Correct `docs_prep.py`, make the pages from the saved raw source, and check every field against that source.
2. Add the page replacement and arms R and Q, with tests that D's answers stay byte for byte the same.
3. Record configuration 6, including the corrected pages and this plan.
4. Run scoring and repairs wholly from the Framework, and test the repair loop there. That test needs a GPU approval of its own.
