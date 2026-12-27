# Phase E plan, stage 1: do full return values, and a checklist item about them, give more clean first drafts? (2026-12-28)

Written for the operator, before any draft of this experiment exists. Approved: the design (`phase-e-design-2026-12-28.md`) and this offline preparation (operator,
28 December 2026). **Not approved yet:** installing this code on the Framework, any GPU work, any guest run. This file is part of configuration 6, so a later change
to it is a new configuration.

## Arms

Everything is as in arm D of phase A. The three arms take turns within one batch and one model server.

| Arm | Library | Checklist |
|---|---|---|
| D (control) | as it is | `research-l2.md` |
| R | 20 Ansible module pages with their full return values (`harness/arms/corrected-pages.json`) | `research-l2.md` |
| Q | as R | `research-l2-fields.md`: one more item, the same at every level |

- **What changes in a page:** only its "Return values" part: nested fields, types of list items, permitted values, samples. `ladder/page_corrections.py` reads all 193 fields back
  from the new text and compares them with Ansible's own output, and refuses a page that differs anywhere else.
- **How it reaches the model:** `harness/docsproxy.py` replaces the part when the page is opened, or when a search returns it. The library and production are not changed.
- **What stays as it was:** the ranking of a search, so a search for a field name does not find the page any better. R and Q are a slightly weak version of a corrected library.
- **Longer than the library would give:** the library cuts parts over 3,000 characters into pieces; for `stat`, `systemd` and `systemd_service` a search in R and Q returns the whole part.

## Repairs are the same for every arm

As in phase A: the same repair prompt, no checklist, **and the library as it is, for R and Q too**. So "clean after two repairs" shows how repairable each arm's drafts are,
not what the corrected pages do for repairing.

## Measures

The primary measure and all definitions are those of `phase-a-plan-2026-12-27.md` ("Measures", "What counts and what is run again"), which stay in force. In short: a clean first draft
deploys, passes every acceptance test at every stage, changes nothing on the second deployment, and holds the integrity guard, in both guest runs.

New and secondary, deciding nothing:

- **How each failure came about**, in four classes: guessed or misread returned fields; a `--format` template or double braces written wrongly; both; something else. One person's reading,
  made from `blind/` (failed drafts under code names, without `GAPS.md`) **before** `analysis.txt` is opened. The files can still hint at the arm, so this is a precaution, not a true blind.
- **What was read:** the pages each draft opened, and the corrected ones among them.

A draft of R or Q that was given an uncorrected page, or any draft for which the library did not answer, is looked at before scoring. It is made again only under the phase A rule for machine failures.

## Decision rule after stage 1

Counted on clean first drafts, 12 for each arm:

1. The candidate is Q if it has at least 2 more than R, otherwise R.
2. Go on to stage 2 if the candidate has at least 4 more than D.

This is a screen for a large improvement. Not meeting it does not show that there is no benefit. The odds are in the design. `harness/stage.py` applies the rule.

Q's item was written after seeing level 2 failures, so level 2 cannot prove it; that takes level 3 and the unseen tasks.

## Running it: the Framework alone

`harness/stage.py` does the drafts, the guest runs, the analysis and the repairs on the Framework. **It finishes with the workstation off.** It needs the host of the test guests and the
documentation library, which run on other lab machines.

| Step | What | Uses |
|---|---|---|
| drafts | 36 drafts; library counts before and after; captures and corrected pages checked | GPU, about 5 h |
| score | 72 guest runs, one at a time | CT 921 on pve-test-vm |
| analyse | counts, the rule, the blind copy | nothing |
| repairs | up to two for each draft that is not clean | GPU, about 3 to 5 h, and CT 921 |

- The model that was loaded comes back after the drafts, stays during scoring, and comes back again after the repairs.
- It stops with the reason in `stage.log` and carries on when started again. The log holds no result. An unfinished guest run or repair round is kept under another name and made again.
- Before the start: the copy of `PRODUCTION_NODES` on the Framework is compared with stable, and nothing else may use the GPU or CT 921.

Start, after approval:

    cd ~/homelab-model-tests/framework/homelab-regen
    setsid nohup python3 harness/stage.py harness/experiment-config/phase-e-stage1.json all --approved > ~/homelab-model-tests/framework/phase-e-stage1.out 2>&1 < /dev/null &

**Not proven yet:** a repair session with the real model, started from the Framework. The transport is tested with a stand-in. One short proof on an old phase A draft comes first, with its own approval.
