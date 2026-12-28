# Phase D design: thinking (draft for review, 2026-12-29)

Written for the operator. **Nothing here is approved: no build work, no GPU, no guest run.** Phase E is closed; arm D of phases A and E (library, instruction, the level's checklist) stays the baseline and is called **Off** here.

## Question

Does Flash-Next produce more clean work when it thinks first, and is it enough to let it think only when repairing?

| Way of working | First draft | Repairs |
|---|---|---|
| **Off** (baseline) | without thinking | without thinking |
| **Repair-only** | without thinking | with thinking |
| **Always** | with thinking | with thinking |

Off and Repair-only have the same first drafts. So two sets of drafts are enough, and every failed Off draft is repaired twice, separately: once without and once with thinking. Comparing the two on the same drafts removes the luck of the draft.

## Why it may help, and why it may not

- **For:** level 3 drafts were shown the right text and misapplied it. In phase E two drafts opened the page that gives `Health` as plain text and still read it as a nested field. More documentation did not fix that.
- **Against:** in 11 of phase E's 21 failures the stack worked and only the playbook's own check of it was wrong. A model that thinks longer may add more such checks. `extra_checks` is therefore watched.
- **Room to improve:** first drafts, much (clean at level 2: 8 of 24, level 3: 4 of 10). Repairs, less: after two of them the baseline has 19 of 24 at level 2 and 8 of 10 at level 3.

Flash-Next has never been run with thinking in this project. Qwen4 has: much slower and not better (`docs/model-testing.md`). That was another model on easier checks.

## The one variable

Thinking on or off, sent with each request. Gufo accepts that switch on the route Claude Code uses (read in its source and documentation, not yet tried), so both arms share one server and take turns.

| Setting | Off | Thinking |
|---|---|---|
| Temperature, top p, top k, presence penalty | 0.7, 0.8, 20, 1.5 | the same |
| Effort | - | the model's default, `xhigh` |
| Longest single reply | 32,768 tokens | 65,536, because thinking counts towards it |
| Time limit for a session | 7,200 s | 7,200 s |

- **The time limit rises from 3,600 s for both.** The longest of the last 82 drafts took 1,538 s and none reached the reply limit, so this should not change Off.
- **The model card, as mirrored, advises other sampling for thinking** (temperature 1.0, top p 0.95, no presence penalty). Using it would change four things at once. The penalty is also fixed when the server starts, so the arms could not take turns.
  The price: a poor result means "thinking with our sampling does not help", not "thinking does not help". Phases B and C cover those settings.

## Steps, each with its own approval

**0. Pilot: 3 thinking drafts (two at level 2, one at level 3) and one thinking repair of an old failed draft.** No guest scoring, no judgement of quality; these drafts are never counted. It answers:

- Do the recorded replies contain thinking in this arm, and none in Off (one short Off request)?
- Does Claude Code send the thinking back in the next turn, and does Gufo accept it?
- How long does it take? Does any reply or session hit a limit, or the conversation get compacted?

Fixed now: if the median draft takes more than 45 minutes, or a reply hits its limit, effort goes down to `medium` and the pilot is repeated once. If that fails too, I stop and report.

**1. First drafts: 8 at level 2 and 8 at level 3 in each arm (32), interleaved, scored twice (64 guest runs).** Level 3 is included because it is where text was misapplied, and because level 2's failures are by now well known to us.

**2. Repairs, up to two for each draft that is not clean.** Off drafts both ways, Always drafts with thinking.

| Step | GPU, estimated | Basis |
|---|---|---|
| 0 | 1 to 3 h | thinking 3 to 5 times slower: **a guess**, the pilot replaces it |
| 1 | 8 to 13 h | Off about 2 h, the rest thinking |
| 2 | 10 to 16 h | about 10 failed Off drafts and 6 failed Always drafts |

GLM is unloaded during GPU work. Everything runs on the Framework alone, as in phase E.

## Rules, fixed before any draft

1. **Always** goes on to confirmation if it has at least 5 more clean first drafts than Off, of 16.
2. **Repair-only** goes on if thinking repairs at least 3 more of the same failed drafts than repairing without it.
3. If both pass, both go on. If neither passes, thinking stays off. As before, that does not show there is no benefit.

| True clean rate of Always (level 2 / level 3; Off 33 / 40 %) | Rule 1 passes |
|---|---|
| 33 / 40 % (no gain) | 5 % |
| 50 / 55 % | 24 % |
| 60 / 65 % | 46 % |
| 70 / 75 % | 69 % |
| 80 / 85 % | 88 % |

| True repair rate without / with thinking, 10 drafts | Rule 2 passes |
|---|---|
| 60 / 60 % (no gain) | 13 % |
| 60 / 80 % | 40 % |
| 50 / 90 % | 79 % |

**So this finds only large gains.** That fits the price: thinking has to be clearly better to be worth several times the time. Rule 2 is weak and only decides what is looked at again.

Reported beside them: clean after two repairs for all three ways, time per clean result, regressions during repair, extra checks, transcription errors, strict integrity. Failures are classed from copies without the arm, before the totals are opened.
A session that ends at a limit counts as a failure of its arm and is named. Definitions, reruns after machine faults and "no looking early" stay as in phases A and E.

## To build first, offline

1. A thinking profile, and the switch in the harness's proxy. Tests that Off's requests stay the same.
2. `run.sh`, `repair-session.sh` and `stage.py`: a thinking setting per arm, two ways of repairing the same draft, level 3 scoring in one stage.
3. A check before scoring that every recorded reply has thinking in the right arm only.
4. Guard 7 and these rules frozen as configuration 7, installed on the Framework before the pilot with its own approval.

## Decisions for you

1. The same sampling in both arms (recommended), or the card's sampling for thinking.
2. Levels 2 and 3 with 8 each (recommended), or level 2 alone with 12.
