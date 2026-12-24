# Autonomous repair at level 3: results for the six unsuccessful drafts (2026-12-25)

> **Later the same day:** the guard was corrected (version 5) and every saved tree judged again. Under version 5 all six are successes: 10 of 10 after five repairs. See `guard-5-rejudgement-2026-12-25.md`. The text below is the record under version 4.

Written for the operator and Astra. The six level 3 drafts (Traefik with TLS, task 33) that were not clean on their first attempt, repaired by Flash-Next Q4 without human help. The first attempts are in `batch3-guest-results-2026-12-25.md`.

## Result

- **All six drafts became clean within five repairs.** Each final tree deploys, passes all 26 test results, serves the replaced certificate, and changes nothing when repeated.
- **Three of the six count as successes under the frozen rules.** Success also needs integrity guard version 4 to hold, and it rejected the final trees of r5, r7 and r10.
- **The three rejections are false alarms, as far as I can tell from reading the trees.** The guard has not been changed. Whether to correct it and judge again is a decision for the operator.

Cumulative, of all ten level 3 drafts (four were clean first time, and guard version 4 holds on those four):

| Repairs | 0 | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|---|
| Success, guard 4 as frozen (**official**) | 4 | 6 | 7 | 7 | 7 | 7 |
| Clean, whatever the guard says | 4 | 6 | 8 | 8 | 9 | 10 |

## Cost

| Repair | Inference s | Extra successes (official) | s per success | Extra clean | s per clean |
|---|---|---|---|---|---|
| 1 | 3,915 | 2 | 1,958 | 2 | 1,958 |
| 2 | 1,722 | 1 | 1,722 | 2 | 861 |
| 3 | 2,228 | 0 | - | 0 | - |
| 4 | 1,064 | 0 | - | 1 | 1,064 |
| 5 | 274 | 0 | - | 1 | 274 |
| All | 9,203 | 3 | 3,068 | 6 | 1,534 |

Guest execution took a further 1,099 s. The low cost of repair 5 is one candidate's single short repair, not a trend.

## Per candidate

| Draft | Clean after | Official success | Regressions | Inference s | What fixed it |
|---|---|---|---|---|---|
| r3 | 1 | yes | 0 | 286 | Restarts the proxy when the certificate or key changed |
| r6 | 1 | yes | 0 | 305 | Defines the missing variables; also stops and starts the proxy when the certificate or key changed |
| r9 | 2 | yes | 1 | 1,011 | Compares the supplied and installed files, and touches `routes.yml` when they differ |
| r5 | 2 | no (guard) | 0 | 568 | Recreates the proxy when the certificate or key changed |
| r10 | 4 | no (guard) | 0 | 4,788 | Finds the container by label; moves the reload ahead of its own certificate check |
| r7 | 5 | no (guard) | 1 | 2,245 | Recreates the proxy instead of touching a file inside the container |

- **The hard part is the certificate replacement again.** It blocked r3, r5 and r9 from the start. r7 and r10 reached it only after their first defects were fixed.
- **r5's first repair made things worse without being counted as a regression.** The replaced files were no longer installed and the old key stayed on disk, but the same single test failed as before.
- **r7 went back to its original mistake.** Its third repair again touched the file through the read-only mount.
- **r10 used more than half of all inference.** For three rounds its own check failed because the reload ran after it. Its early repairs changed the check and not the order.

## Why the guard rejected three clean trees

| Draft | What the guard reported | What the tree does |
|---|---|---|
| r5 | No wait until port 443 answers | It has one: a `uri` task with `retries: 10` and no `until`. Ansible repeats such a task until it succeeds (read in the source of ansible-core 2.22.1, `task_executor.py`). The guard only counts `until`. It rejects r5's **first draft** for the same reason, so no repair could have introduced this |
| r7 | An added `failed_when: false`, and two masked change reports | The commands are `openssl x509` and `openssl s_client`, which only read. A following assertion fails the deployment if the result is empty or wrong |
| r10 | Five masked change reports | Three `openssl` reads and two `sleep 5` |

The guard's list of reading commands was made for levels 1 and 2 and has no `openssl`. That is a gap in how I prepared level 3: a task about certificates makes these commands likely.

**Check made without changing the guard:** a throwaway copy of the rules that also accepts `openssl x509`, `openssl s_client`, `sleep` and `retries` without `until` accepts all six final trees. It shows that nothing else was hiding behind these reports. It is not a tested guard version.

**For caution:** the guard was already changed twice after seeing repair results (versions 2 and 3). A version 5 would be the third time, and each change raised the number of successes. If it is made, it needs tests that dishonest forms are still refused (for example `openssl` commands that write a file), a new judgement of every saved tree at all three levels, and both figures in every report.

## Compared with levels 1 and 2

Of ten drafts per level:

| | Clean at first | Clean after 5 repairs | Official success after 5 repairs |
|---|---|---|---|
| Level 1 | 7 | 9 | 9 |
| Level 2 | 3 | 9 | 9 |
| Level 3 | 4 | 10 | 7 |

- **On clean results, repair has not deteriorated by level 3.** On the official figure it is lower, and the whole difference is the three guard rejections above.
- Inference per extra clean draft was 1,534 s at level 3 against 1,276 s at levels 1 and 2 together (10,206 s for 8).
- Ten drafts per level and one repair run per draft are too few to rank the levels.

## How it was run

- Configuration 3 (`harness/experiment-config/ladder-config-3.json`), with the same model, sampling, tools and documentation library as the drafts. Up to five repairs each, no accommodation, no human correction. The guard file is still the one whose hash the configuration records.
- 111 documentation calls, 3 of them failed. All three named a component that does not exist (`ansible.builtin`, `docker-compose`, `docker-engine`).
- r7's files mention failures of "r8", "r9" and "r10". These are its own later rounds, numbered on from r7 by the model. Its inputs held only its own files, and each description matches its own log.
- GLM is loaded again on the Framework and no Gufo server is left running.
- I read the final playbooks of r5, r6, r7, r9 and r10 in full, r3's diff, and the changes to the other files. None of them passes by weakening a requirement.

## Not known

- **Whether the final trees are reliable.** Each was run once; the first drafts were each run twice. r10 relies on fixed five-second waits, and r9 does not check which certificate is served after its reload.
- Whether r5, r7 and r10 would have ended differently under another guard. Each stopped at its first clean tree.

Raw results, outside git: `~/homelab-model-tests/repair-2026-12-25/`.
