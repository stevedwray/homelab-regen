# Phase E, stage 1: results (2026-12-28)

**Closed by the operator on 29 December 2026.** Arm D stays the baseline, the corrected pages are not loaded into the shared library, there is no stage 2.
With guard 7 (`guard-7-rejudgement-2026-12-29.md`) Q has 4 clean first drafts instead of 3, and 8 instead of 7 after repairs. The decision is the same. The tables below keep the verdicts of the frozen guard 6.
Next: `phase-d-design-2026-12-29.md`.

Written for the operator. Plan: `phase-e-plan-2026-12-28.md`. Configuration 6, unchanged before and after every step. The whole stage ran on the Framework, 02:01 to 12:03 UTC, without a stop.

## Result

**The rule for stage 2 is not met.** The candidate is R (Q has fewer than R); it needed 4 more than D and has 2 more. This does not show that full return values have no benefit.

| Level 2, 12 drafts each | D (library as it is) | R (full return values) | Q (R and the checklist item) |
|---|---|---|---|
| **Clean first drafts** | **5** | **7** | **3** |
| Clean after at most two repairs | 9 | 11 | 7 |
| Repaired to success | 4 of 7 | 4 of 5 | 4 of 9 |
| Median time for a draft | 447 s | 452 s | 407 s |

- No difference between arms is more than chance could give: R against D, two-sided exact test 0.68; R against Q 0.21.
- D had 3 of 12 in phase A and 5 of 12 now, so the control alone moves by 2.
- The two guest runs agreed on all 36 drafts. Library counts unchanged; every draft got the pages of its arm.
- Repairs used the library as it is for every arm, so they say nothing about the corrected pages.

## One verdict is an evaluator fault: Q 10

Q 10 deployed cleanly in both guest runs, but guard 6 cannot read Ansible's valid `!unsafe` tag, saw no tasks at all and refused the draft. It was therefore never offered a repair. Counted as clean,
Q has 4 of 12, and 8 after repairs. The decision is the same. The frozen verdict stands in the table. No other draft of this stage uses the tag.

## Why drafts failed

Classed from copies without the arm, before the totals were opened (`classes-before-unblinding.json`). The messages of three of the five classed by inference were then checked and agreed;
the other two (R 2, Q 1) hide their output, so their cause is read from the code.

| Cause | D | R | Q |
|---|---|---|---|
| Looked for health or state under a nested field that does not exist (`State.Health.Status`) | 3 | 2 | 0 |
| Took a non-empty `Publishers` to mean a published port | 0 | 1 | 3 |
| Wrote a `--format` template or double braces wrongly | 0 | 0 | 0 |
| Something else | 4 | 2 | 6 |

"Something else": `command` with a list under `cmd` instead of `argv` (D 4, Q 1, Q 9); an invented option, filter or variable name (Q 3, R 10, R 7); a module option too new for the guest's Compose (D 6);
a tuple compared with a list (D 7); a backslash too many in a pattern (D 9); an extra container left in the project (Q 7); a dollar sign escaped by mistake (Q 12); the guard fault (Q 10).

In 11 of the 21 the containers passed every acceptance test after the first deployment and only the playbook's own check was wrong.

## What this suggests, not proved

- **The corrected pages opened a new trap.** All 4 drafts that check `Publishers` had the corrected page, and all 4 failed on it. No D draft checks it; the page as it is does not show the field.
  The new text, which is Ansible's own, says "The port that is published". On the guest the list was not empty although the acceptance test found no published port.
- **The page alone does not stop the old guess.** R 5 and R 8 opened the page that gives `Health` as plain text and still wrote `Health.Status`. No Q draft did, but 0 against 2 or 3 of 12 is little evidence.
- Most of Q's other failures have nothing to do with the new item.

## Recommendation

1. Close phase E. D stays the baseline. Do not load the corrected pages into the shared library, at least not without a note about `Publishers`.
2. Before the next batch: guard 7 that reads `!unsafe`, with the earlier drafts judged again offline to see whether any verdict changes.
3. Do not adjust the page and try again on level 2: the change would be fitted to these failures.

Raw data, outside git: `~/homelab-model-tests/ladder-phase-e-stage1-2026-12-28/` (also on the Framework).
