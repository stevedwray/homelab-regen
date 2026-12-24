# Readiness report: consolidation and level 3 (2026-12-24)

Written for the operator and Astra. Everything here was done offline from saved files and local throwaway containers without a network. No GPU, validation guest or production system was used.

**Level 3 is designed but not ready to run.** It needs an offline build, a new guest snapshot, and calibration. Four decisions are listed at the end.

## 1. Where the results stand

| Repairs | 0 | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|---|
| Level 1, of 10 | 7 | 8 | 9 | 9 | 9 | 9 |
| Level 2, of 10 | 3 | 6 | 8 | 8 | 9 | 9 |
| Both, of 20 | 10 | 14 | 17 | 17 | 18 | 18 |
| Inference in that round, s | | 3,496 | 1,871 | 915 | 2,500 | 1,424 |
| Per additional success, s | | 874 | 624 | none | 2,500 | none |

- **Two repairs is a sound benchmark.** Repairs 3 to 5 cost 4,839 s, 47 percent of all repair inference, for one more success.
- **The pooled figure hides the difference between levels.** First attempts fell from 7 of 10 to 3 of 10; after five repairs both levels are at 9 of 10. So far repair makes up for the added difficulty.
- **The 18th success rests on guard version 3**, which I corrected after seeing the results. Without it the final figure is 17 of 20.
- These are single batches of ten. 9 of 10 is compatible with a true rate anywhere from about 55 to nearly 100 percent.

## 2. Consolidation

**Tests.** The full suite passes, including the 16 spec tests, plus 4 new tests for the configuration freeze.

**Guard version 3.** All 20 first drafts and all 34 repair rounds were judged again. None of the first drafts contains any suppression or masked change. Two rounds are flagged, both correctly and neither clean: L1 r2 after repair 5, and L2 r3 after repair 1.

**Loophole found in the guard.** It judges a command line by its first command, so `docker compose ps; docker compose up -d` counts as read-only. I checked every task in the 54 saved trees that is marked as never changing: none uses this. I have not fixed it, because that would be a third change after the results. It should be closed together with the level 3 rules, as version 4.

**`PassThroughPattern: #` is sound.** I ran the 3.7.5 daemon from the level 1 package set, with TCP wrapping, which is off by default, replaced by a stub.

| Setting | Value the daemon reads | Tunnels |
|---|---|---|
| Shipped default | the two built-in hosts | those two allowed |
| `.*` (control) | `.*` | all allowed |
| empty (the reference) | empty | all refused |
| `#`, also without a space or with text after it | empty | all refused |
| `^$`, `$^`, `a^b$` | as written | all refused |
| `(?!x)x` | none | the daemon does not start |

A later configuration file can still override it, which is equally true of the reference. It is an obscure way to write an empty value, but not a fragile one.

**Configuration frozen.** `harness/experiment-config/ladder-config-1.json` records the evaluator, guard, prompts, packets, sampling, serving command and orchestration by hash. `python3 harness/freeze.py verify <file>` reports any change. Two things were never recorded: the hash of the model file and the Gufo build.

## 3. The two persistent failures

Neither is simply the model failing to repair.

**L1 r2 is partly our defect.** Three things combined:

1. *The packet contradicts itself.* It calls the password the "login for the cache's report and maintenance page", and its smoke test requires the report page to answer without a login. The draft checked for a refusal, which the first sentence supports.
2. *The feedback discounts the decisive evidence.* It reported "9 of 9 met", followed by "the checks could only find the application unfinished" and "No acceptance tests could be meaningful yet". In fact the application was correct and only the draft's own check was wrong.
3. *The model then blamed the wrong cause.* It decided the page was open because of `PassThroughPattern`, which is unrelated. Its changes to that setting broke the deployment in repairs 1, 3 and 4.

By the ladder's own order of classification this is a specification defect before it is a model one. The other nine drafts did not fail on it.

**L2 r3 is mainly a model failure.** The compose file had `$${AUTHENTIK_POSTGRES_PASSWORD}`; the doubled `$` is an escape, so the database's password was the literal text. Removing one character fixes it.

- The model never named this in five repairs. It assumed that special characters in the password were being altered, and redesigned the delivery each time: a base64 copy decoded to a second file, then a temporary mount, then `env_file` with `format: raw`.
- One of its explanations, that the PostgreSQL image decodes base64 by itself, is invented.
- The feedback showed that the login failed, but not what password the container had received.
- Its last attempt also met a gap in our packet. The library documents `format: raw` for compose 2.30 and later. The guest has 2.26.1, and the packet does not say so. That attempt would have failed anyway, because it no longer set `POSTGRES_PASSWORD`.

## 4. The Docker health-check failures

**This is a documentation gap, followed by guessing.**

- The local copy of the library has no reference page for `docker compose ps` or `docker inspect`. The Ansible module's page describes `containers` only as "a list of containers associated to the service".
- What the searches returned was incidental: a Minecraft image's health-check page, a MariaDB guide, a Redis tutorial.
- The Minecraft page shows `{{.State.Health.Status}}`, which is correct for `docker inspect`. The drafts used the same path on the module's result, where `State` is plain text.
- Several candidates recorded that the format was undocumented, and used a guess anyway.

**Redundant checks matter more than the headline suggests.** They were the first failure in 6 of the 10 unsuccessful drafts (L2 r4 to r8 and L1 r2), and a later one in two more (L2 r1 and L2 r3).

**Proposed experiment, not started:** ten level 2 drafts with your "prefer the simplest implementation" instruction, against the existing 3 of 10. Ten drafts can only show a large effect: 8 of 10 would be suggestive (p = 0.07), 9 of 10 convincing (p = 0.02). The common rules now warn that exit code 0 "proves nothing by itself", which may be encouraging the extra checks, so the wording of both should be reviewed together.

## 5. Level 3

Full design: `level-3-design-2026-12-24.md`.

**Task.** Put Traefik v3.7.18 in front of a small application that is already running: HTTPS with a supplied certificate, HTTP redirected, one host name routed, nothing else exposed, and a replaced certificate served after the next run. There are ten acceptance tests, twelve seeded defects and two legitimate variants that must pass.

**The likely separator is certificate replacement.** Traefik keeps serving the old certificate when only the files change. I confirmed that locally on v3.6.7.

**Documentation coverage.**

| Need | In the local copy of the library |
|---|---|
| Static certificates, redirect, file provider, host routing, dashboard off, TLS options | Yes, for the pinned version |
| Certificate not reloaded when its contents change | Yes, in the FAQ |
| Compose networks, ports, read-only mounts | Yes |
| Ansible copy, file, uri and compose modules | Yes, added in corpus 2 |
| `docker compose ps` and `docker inspect` output | **No**, the same gap as level 2 |

This shows that the pages exist, not that a search ranks them. The ranking check needs the live library, whose query embedding uses the embeddings server, so I did not run it.

**Prerequisites**

1. The offline build listed in the design.
2. The Traefik v3.7.18 image. The guest has nginx, which can serve as the backend, but not Traefik.
3. A new snapshot with the image loaded and the backend running.
4. The gates: the reference passing four times, every control failing as named, and the documentation check.

**Estimated runtime**

| Stage | Estimate | Basis |
|---|---|---|
| Offline build, my time | about 30 minutes | the amount of code and text to write, plus test runs |
| Gates in the guest | about 1 hour | 18 runs at 1 to 3 minutes; level 3 has four deployments and a restart |
| Ten drafts, GPU | 1.5 to 2.5 hours | levels 1 and 2 averaged 6 to 9 minutes a draft |
| Scoring the drafts, two runs each | 20 to 60 minutes | as for the gates |
| Repairs, GPU | 1.5 to 3 hours likely, about 12 at worst | 425 s average per repair so far, 833 s in the slowest round |

## 6. Decisions and approvals

**Decisions**

1. **Facts for `ladder_proxy`.** Approve the design's facts for `spec/ladder.pl`, or change them.
2. **The feedback wording.** I recommend leaving it frozen for level 3 so the levels stay comparable, and testing a corrected version separately. The cost is that a candidate like L1 r2 may fail for our reason; I would label it as such.
3. **The level 1 contradiction.** I recommend correcting the sentence before level 1 is used again, for example for Qwen4, and recording that as a new configuration.
4. **The Docker reference pages.** I recommend not adding them before level 3, for the same reason, and adding them before the simplicity experiment only if both arms are rerun.

**Approvals, each needed later and separately**

| Approval | For |
|---|---|
| Validation host | Fetch the Traefik image on a temporary staging guest, create the snapshot, run the gates |
| Live library, read-only | The documentation ranking check |
| Framework | Install the new code, and record the model file's hash and the Gufo build |
| GPU | Ten drafts, then repairs |

The Qwen4 comparison needs nothing further from level 3 than its frozen configuration. Levels 1 and 2 are ready for it once decision 3 is settled.
