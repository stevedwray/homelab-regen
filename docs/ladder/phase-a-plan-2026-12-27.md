# Phase A plan: does the simplicity prompt give more clean first drafts? (2026-12-27)

Written for the operator, before any draft of this experiment exists. Approved: the three decisions and the seven offline items (operator, 27 December 2026). Not approved
yet: installing this code on the Framework, any GPU work, any guest run. This file is part of configuration 5, so a later change to it is a new configuration.

## Question and arms

Flash-Next Q4 on Gufo with Claude Code, everything as in the earlier batches. One thing differs between the arms: the text added to the drafting prompt.

| Arm | Drafting prompt |
|---|---|
| D (control) | documentation library, instruction, the level's research checklist (`harness/arms/research-l<level>.md`) |
| S | the same file, unchanged, then the operator's simplicity text word for word (`research-l<level>-simple.md`; a test compares them) |

- **S is a combined intervention.** Its text asks for simple code, asks for unfamiliar return structures and syntax to be checked, and forbids undocumented fields. A result
  belongs to the whole text. If S wins, a follow-up separates simplicity from "no undocumented fields".
- **D is made again.** The 30 older drafts are background, not the control: level 1 had other wording, and six of them were drafted before the library changes of 23 December.
- **The documentation corpus does not change during phase A** (corpus 2: no page added, removed or indexed again). `harness/docsproxy.py` checks before a batch only that the
  library answers, so the component and chunk counts are read before and after each batch and recorded. If they differ, the batch is not used for the comparison.

## Stages

| Stage | Drafts per arm | Repairs |
|---|---|---|
| 1 Screening | 12 at level 2, 6 at level 1 | up to 2 for each draft that is not a success |
| 2 Confirmation, only if stage 1 says so | 8 more at level 2, 10 at level 3 | up to 2 |

The arms take turns within one batch and one model server, and take turns at going first (`harness/arms/run.sh`, `ARMS="D S"`). The repair manifest alternates them too.

**Repairs use the same prompt for both arms, without the simplicity text**, as every repair so far did (`repair_batch.py` sends no arm text). So "clean after two repairs"
measures how repairable each arm's drafts are, not how the text affects repairing.

## Measures

| Measure | Role | How |
|---|---|---|
| Clean first drafts | **primary** | `autorepair.outcome` "clean": deployment 1 succeeds, every acceptance test passes at every stage, deployment 2 changes nothing; and the guard holds, the draft compared with itself as before. Each draft runs twice from the clean snapshot; clean means both times |
| Clean after at most two repairs | second | the same, and the integrity guard (version 6) holds against the first draft |
| Strict first-draft integrity | secondary, reported beside the primary, decides nothing | `integrity.check_first_draft`: the draft compared with an empty tree |
| Transcription errors | secondary | `harness/exact_values.py`, then a person's reading; category in `docs/evaluator-versions-and-classification.md` |
| Complexity | secondary | `harness/complexity.py`: tasks and checks first; extra checks, code lines and files beside them |
| Time, requests, tokens, lookups, tool errors, lost working tests in repair | descriptive | run records and `requests.jsonl.gz` |

**Complexity** is defined in `harness/complexity.py`. In short: a task is an Ansible task with a module, handlers included; a check is a task that only looks; an extra check is
one beyond the 3, 4 or 5 the specification asks for at level 1, 2 or 3. It shows whether S did what it says, and never makes a draft better or worse by itself.
The 30 older drafts, median and range:

| Level | Tasks | Checks | Extra checks | Code lines |
|---|---|---|---|---|
| 1 | 12 (11 to 18) | 3 (2 to 7) | 0 (0 to 4) | 82 (79 to 140) |
| 2 | 8 (6 to 10) | 3.5 (2 to 6) | 0 (0 to 2) | 104.5 (83 to 114) |
| 3 | 18.5 (16 to 29) | 8 (6 to 16) | 3 (1 to 11) | 200 (175 to 256) |

## Decision rule after stage 1

Go on to stage 2 only if **both** hold, counted on the primary measure:

1. at level 2, S has at least 4 more clean first drafts than D (of 12 each);
2. at level 1, S has at most 1 fewer than D (of 6 each).

- **This is a screen for a large improvement.** Not meeting it does not establish that the prompt has no benefit; the report will say so in those words.
- Odds, computed exactly, with D at 30 % clean at level 2 as in the older drafts:

| True level 2 rate of S | Meets rule 1 |
|---|---|
| 30 % (no gain) | 6 % |
| 50 % | 32 % |
| 70 % | 73 % |
| 80 % | 88 % |

- Rule 2 fails by chance in 17 % of cases when both arms are at 70 % at level 1 and nothing is wrong. Together, a true 30 % to 80 % gain passes both rules in about 73 % of cases.
- Rule 2 catches only serious harm: a fall from 70 % to 40 % still passes it 42 % of the time.
- The other measures explain the result. None of them can overturn it.
- Stage 2 pools the level 2 drafts of both stages (20 per arm). Because stage 1 chose to go on, the pooled difference leans in favour of S; stage 2's own drafts are reported separately too.

## What counts and what is run again

- A draft that times out, stops early or writes no playbook **counts as not clean**. It is not replaced.
- A draft is made again, under the same number, only when the model never had its chance: no request reached it, the server or the library stopped, or the machine failed. A guest run is repeated
  only when the guest or its host failed. Each case is written down with its evidence, for both arms alike, before its result is known where that is possible.
- If the two guest runs of a draft disagree, it is not clean, is classed as a timing race, and is listed.
- No look at the counts before a stage is complete, and no added drafts to reach a threshold.
- Nothing that decides a result changes after the first draft: evaluator 2, guard 6, the definitions here. If a defect is found, the frozen version's result stays the official one and the corrected one is
  reported beside it.
- The prompts are not adjusted to what the acceptance tests are known to contain.

## Captured requests

Every model request and raw reply is kept with the run (`requests.jsonl.gz`, readable by its owner only, outside git). Headers are never kept, so the key is not in it, and neither is Claude Code's `metadata` with its device
and session id. Anything shaped like a credential is replaced and counted (`harness/capture.py`). `python3 harness/capture.py FILE` lists a session and searches it again; it is run on every file before a batch is reported.
The capture sees what the harness sends to the server, not the text the server builds from it with the chat template.

## Order of the later phases

A, E, D, F, B, C, G, I, H, J, each needing its own approval. Unseen tasks are defined early and kept for phase K: nobody drafts against them, tunes a prompt on them or shows them to the model before that.
They are not defined yet.
