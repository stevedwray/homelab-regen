# Phase D: thinking, beginning with paired repairs (revision 2, 2026-12-29)

Written for the operator and Astra. Revision 1 (same file, commit 9892302) compared thinking under our own sampling and started with first drafts; Astra's review replaced both.
**Approved by the operator on 29 December: freezing and installing configuration 7, and the pilot. Not approved: blocks 1 and 2, any guest run, any push or merge.**

## 1. The two configurations

| Setting | Baseline (Off) | Thinking | Source of the thinking value |
|---|---|---|---|
| Thinking | off | on | - |
| Temperature | 0.7 | 1.0 | publisher's card, model file |
| Top p | 0.8 | 0.95 | publisher's card, model file |
| Presence penalty | 1.5 | 0 | publisher's card |
| Top k / min p / repetition penalty | 20 / 0 / 1.0 | the same | publisher's card |
| Effort | - | `xhigh`, the model's default | publisher's card, chat template |
| Earlier thinking | - | kept in the conversation, the default | publisher's card |
| Longest reply | 32,768 tokens | the same | our choice, see below |

- **Verified:** Hugging Face, `Qwen/Qwen3.8-Flash-Next`, README.md and generation_config.json, read on 29 December (README sha256 `5c151489…e104`). Gufo has the same presets built in for each mode.
- **Our server forces a penalty of 1.5 on both modes.** The thinking arm therefore sends its own values with each request, which override the server's. The baseline's server command and requests stay as they were.
- **Tested** with the real Claude Code against a stand-in model: each arm sends exactly these values, and Claude Code hands earlier thinking back. **Read in Gufo's source but not tried:** that Gufo accepts the penalty and the thinking switch on this route. The pilot shows it.
- **Longest reply:** the publisher advises far more. Our repair sessions already reach 66,000 prompt tokens of 131,072, so a larger reply could overflow the context. If the pilot reaches the limit, it goes to 49,152 for both arms.

As Astra says, this compares two complete configurations. It cannot tell which setting made a difference.

## 2. Candidates and selection

The pool is every failed first draft of levels 2 and 3 made with the baseline prompt: 29. Each was sorted by what its first run showed. How its earlier repairs went was not used.

| What the first run showed | Level 2 | Level 3 | Block 1 | Block 2 | Pilot |
|---|---|---|---|---|---|
| Service worked, the playbook's own check stopped it | 18 | 2 | 7 + 2 | 8 | 3 left over |
| Stopped before the service worked | 4 | 1 | 2 + 1 | 2 | |
| Playbook finished, a test or the second deployment failed | 1 | 3 | 1 + 3 | 0 | |
| **Total** | **23** | **6** | **16** | **10, and up to 6 new** | |

- `harness/select_pairs.py` draws with a fixed seed; names and hashes are in `harness/experiment-config/phase-d-pairs.json`.
- **Level 3 has only six failed drafts.** Block 2 would make 10 new baseline drafts at level 3 and use up to six that fail, in order of their number.

## 3. How a pair runs

- The original draft is executed once under the frozen evaluator. Both arms get that same run and the same feedback text. If it passes this time, it leaves the comparison for both arms.
- Up to two repairs per arm, each in a fresh session; which arm goes first alternates. Every tree of every round is kept.
- Before the analysis, the recorded replies must show thinking in the thinking arm only, no refused request, and an unchanged library.
- Everything runs on the Framework alone (`harness/paired.py`) and can be resumed.

## 4. Sample size and rule

The measure is **clean after at most two repairs**. The lead is the pairs only thinking gets clean, minus the pairs only the baseline gets clean.

| After | Lead | What follows |
|---|---|---|
| Block 1 (16 pairs) | 5 or more | promising: propose a confirmation |
| | -1 or less | stop |
| | 0 to 4 | block 2 |
| Block 2 (up to 32 pairs) | 4 or more | promising: propose a confirmation |
| | 3 or less | thinking stays off; no benefit shown, none disproved |

| True clean rate after two repairs, baseline about 65 % | Called promising | Needs block 2 |
|---|---|---|
| 53 % (thinking is worse) | 1 % | 24 % |
| 65 % (no difference) | 12 % | 58 % |
| 78 % | 56 % | 76 % |
| 85 % | 83 % | 70 % |
| 91 % | 95 % | 55 % |

Simulated, with drafts that differ in difficulty. "Promising" is not adoption: about one in eight useless changes would pass.

Reported besides: success after one repair, wins, losses, ties, regressions, integrity violations, failure mechanisms that persist (classed without the arm's name), time, tokens, and both per clean draft.

## 5. Pilot and GPU time

Three thinking repairs or drafts and one baseline repair, on drafts outside the comparison: one level 2 draft repaired in both arms, a second one with thinking, and one new level 3 first draft with thinking. No guest run, nothing judged, nothing counted. It has to show:

1. thinking in the replies of the thinking arm only, and handed back;
2. no refused request, no reply at the limit, no session cut off (limit 7,200 s, both arms);
3. how long it takes.

| Step | GPU time, estimated | Guest runs |
|---|---|---|
| Pilot | 1 to 2 h | 0 |
| Block 1 | 10 to 16 h | about 75 |
| Block 2, if needed | 11 to 17 h | about 95 |

Basis: a baseline repair takes about 9 minutes and a draft needs about 1.5 of them. Thinking is assumed to add 10,000 to 30,000 tokens per session at the measured 26 tokens a second, which makes it 1.7 to 3 times slower. **That assumption is untested.**
If the pilot puts block 1 above 24 hours, I come back before starting it.

## 6. Should first drafts with thinking wait for the repairs?

**Wait, but do not require a gain.** Repairing with feedback and writing without it are different skills, so a neutral repair result says little about drafting.

- Block 1 says "stop": no drafting experiment.
- Otherwise: propose it after the repairs, sized with the measured times, with clean after two repairs as its primary measure. If thinking repairs are promising, both arms of it repair with thinking.

## 7. Where I disagree, or would add something

1. **There is little room above the baseline.** With the budget and guard as now, 20 of these 29 drafts already came clean within two repairs. A real but modest gain will often look like nothing. Success after one repair (14 of 29) has more room and is shown beside it, without deciding.
2. **Only failed drafts are tested.** That suits a question about repair. It does not measure the whole way of working; the drafting experiment does.
3. **Most of the pool is one mechanism,** a wrong self-check on a working stack (18 of 23 at level 2). The mixture is representative, so a gain may be a gain on that mechanism. Results are shown for each kind.
4. **Reusable patterns (the new phase):** agreed. We know these failures well by now, so patterns written from them can only be judged on tasks nobody has tuned to. The unseen tasks should be defined before that phase starts.
5. **Converter:** corrected in the code since phase E, and the 20 pages are ready. Loading them changes the library, so it should wait until phase D has finished, with its own approval. They need a note on `Publishers`: all four drafts that used that field misread it.

## Research order from here

D thinking, F repair workflow and feedback, new: reusable patterns, G task decomposition, B and C temperature and presence penalty, I context, H secondary sampling, J inference speed, K unseen tasks.

## Next, each with its own approval

1. Freeze configuration 7 (guard 7, this plan, the pairs), install it and the drafts on the Framework, run the pilot.
2. Block 1. 3. Block 2, if the rule asks for it.
