# Batch 3 guest results: level 3 (2026-12-25)

Written for the operator and Astra. Ten independent first-attempt drafts of level 3 (Traefik with TLS, task 33) from Flash-Next Q4, scored in the level 3 guest. No repair has been run.

## Result

**4 of 10 drafts are clean** (r1, r2, r4, r8). A clean draft deploys, passes all 26 test results over four deployments and a restart of the container runtime, and changes nothing when repeated.

| First attempt | Level 1 | Level 2 | Level 3 |
|---|---|---|---|
| Clean | 7 of 10 | 3 of 10 | **4 of 10** |
| Deployment 1 fails | 1 | 6 | 3 |
| Deploys, but a test fails | 0 | 1 | 3 |
| Deploys, but repeating it changes something | 2 | 0 | 0 |

Ten drafts per level cannot separate 3 from 4 of 10. What the table supports is that levels 2 and 3 are both harder than level 1 for a first attempt; it does not show that level 3 is easier than level 2.

## What was run

- Drafting: Framework, 2026-12-24 18:55 to 20:28 UTC, configuration 3 (`harness/experiment-config/ladder-config-3.json`). 5,535 s of drafting in all, 382 to 880 s a draft. The mean is 554 s, against 465 s at level 1 and 379 s at level 2. The loop guard never acted. GLM was restored.
- Scoring: every draft twice in CT 925, snapshot `clean-l3` restored before each run, no `--accommodate`. Run ids `b3-task33-rN-a` and `-b`. **The two runs of every draft agree** on exit codes, changed tasks, failing tests and state differences.
- The harness's static check passed all ten, so again it did not predict the guest result.

## The six failures

| Draft | What fails | Cause, read in the draft and its log |
|---|---|---|
| r3 | The replaced certificate is not served | Relies on `routes.yml` being rewritten by the deployment. Its content is unchanged, so Ansible leaves it alone. Its last task then reports success without looking at the served certificate |
| r5 | The replaced certificate is not served | Its reload task sets the file's existing mode again (`state: file`), which changes nothing. Its GAPS.md marks this as a guess |
| r9 | The replaced certificate is not served | Touches `routes.yml`, which would work, but only if the routes file or the compose state changed. It never asks whether the certificate or key changed |
| r6 | Deployment 1, writing the routes | A template uses `proxy_backend_container`, which is not defined anywhere |
| r7 | Deployment 1, in a handler | Touches `routes.yml` from inside the container, where the folder is mounted read-only as the task requires |
| r10 | Deployment 1, in the draft's own final check | Looks for a container called `proxy-stack_traefik_1`; compose version 2 names it `proxy-stack-traefik-1` |

- **The certificate replacement is what separates the drafts.** Four of the six failures (r3, r5, r7, r9) are in how the draft makes Traefik reload. All ten were shown the FAQ text that says a watched file must change, so this is not a documentation gap: the advice was found and then applied wrongly.
- **r7 and r10 left a working proxy behind.** Every test that ran after deployment 1 passes on it; what fails is the playbook. Level 2 r4 to r8 failed in the same way. Their later stages did not run, so it is not known whether they would pass them.
- **None of the six is a fault of the specification, the tests or the guest**, as far as the logs and drafts show.

## Documentation library

Four lookups failed over the ten drafts. Three (r6 twice, r10 once) named the component `community-docker`, which does not exist, and got no list of close names (the known service fault). One (r7) asked for a page that does not exist.
None is connected to the failures above. The library had the same version throughout and was not redeployed.

## Not known

- Whether the six are repairable with the feedback they would get. That is the repair experiment.
- Whether r6 has further defects behind the first one.
