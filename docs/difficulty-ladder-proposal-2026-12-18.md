# Difficulty ladder: proposal (2026-12-18)

Written for the operator and Astra. A proposal only: nothing built, nothing run, no GPU, no guest used. Facts below come from the spec,
the validation harness and one read-only look at CT 921 (`val-authentik`, `clean-base` snapshot).

## 1. What exists that the ladder can reuse

| Item | State |
|---|---|
| Spec | 10 services, 992 lines. `apt_cacher` (systemd, 49 lines), `authentik` (docker_compose, 11 numbered steps). Steps 6-8 are the stack, 9 the user and group, 10 the LDAP and identity objects. |
| Guest CT 921 | Offline. Images present: `nginx:1.30-alpine`, `redis:alpine`, `postgres:16-alpine`, authentik server and ldap 2026.8.5. A validation CA is on the guest. **No apt mirror and no cached packages** (2 files in `/var/cache/apt/archives`). |
| Acceptance | 12 tests, evaluator v2. Tests 1, 2 and 12 (`users`, `group`, `no_extras`) need only the API; the other nine need the LDAP objects. |
| Tooling | `run_candidate.py` (snapshot restore, two passes, pull), `feedback.py`, `autorepair.py` (5 rounds, best and final kept, isolation check), `accommodate.py`, `synthetic_env.py`, `scan_error_acceptance.py`, the arms and the docs proxy. |
| Evidence at level 6 | Of 8 Authentik candidates, none passed first time. The best needed 18-21 sequential patches. So level 6 is known to be above the first-attempt envelope; it stays as the ceiling benchmark and is not rerun until lower levels are characterised. |

## 2. The ladder

The Authentik spec already divides along the ladder, so levels 2 to 6 extend one service and need no new images. Level 1 is the exception.

| L | Task | New capability over the level below | Spec subset | Starts from |
|---|---|---|---|---|
| 1 | Package cache as a native systemd service (`apt_cacher`) | files with owner and mode, package install, a service with restart-on-change, a secret in a config file | steps 3-9 without the lab roles (stand-in base role) | new snapshot `clean-l1` holding an offline `.deb` repo |
| 2 | Authentik data tier: PostgreSQL and Redis in compose with persistent volumes | container runtime, compose, volumes, secrets from `.env`, user and group IDs, health | authentik steps 6-7, database and cache only | `clean-base` (images present) |
| 3 | Add the Authentik server and worker behind nginx with TLS | multi-container ordering, certificate and key permissions, readiness waits, a reverse proxy verified against a CA | steps 5, 7, 8 | `clean-base` |
| 4a | Configure an application through its API: operator user, password, group | an authenticated API, create-if-missing, idempotent create | step 9 | **new snapshot `clean-l3-running`**: stack already up, bootstrap token set |
| 4b | The bind flow: stages, ordering, bindings | objects that reference each other, an order that matters | the flow part of step 10 | `clean-l3-running` |
| 5 | The LDAP provider, application, service user with role, outpost and its token | several dependent objects and a second service (the outpost) consuming the first's output | step 10 | `clean-l3-running` |
| 6 | The whole of steps 1-11 | everything, with the lab roles and the second pass | all | `clean-base` (existing candidates) |

Levels 4a to 5 start from a running stack. This costs one snapshot, makes each execution a few seconds instead of minutes, and means a
failure at 4 or 5 cannot be a deployment failure. That separates "can it call an API correctly" from "can it deploy and then call an
API", which the existing Authentik runs cannot do.

## 3. Independent acceptance criteria per level

Every level also records: first-pass success, second-pass changes (expected zero), whether any service restarted on pass 2, and the
state difference between passes. Negative tests must require an explicit rejection (the v2 rule), not any failure.

| L | Functional | Security and negative | Idempotency |
|---|---|---|---|
| 1 | package installed, service enabled and active, port 3142 answers, `acng-report.html` returns 200 with the admin login, data directory owned by the service user, no HTTPS pass-through in the config | report page returns 401 with no login and with a wrong password; `security.conf` mode 0640 and group `apt-cacher-ng`; password not in the process list or log | pass 2: 0 changed, same service start time; a changed password changes one file and restarts once |
| 2 | both containers healthy; right password logs in; sentinel row and key survive `down` then `up` | wrong password rejected with SQLSTATE 28P01; database and cache not published on any host port; `.env` mode 0600; Redis runs as 999:1000 | pass 2: 0 changed, container IDs unchanged |
| 3 | `/-/health/live/` and `/-/health/ready/` return 200 over HTTPS verified against the CA; certificate names include `localhost` and `127.0.0.1`; the worker can read the key | TLS 1.2 or newer only; plain HTTP is refused or redirected; key not world-readable | pass 2: 0 changed, no restart |
| 4a | operator exists, password flow completes, member of `homelab-admins` (existing tests 1, 2) | wrong operator password rejected; nothing else created (test 12) | pass 2: 0 changed |
| 4b | flow has identification and login stages in order and a bound password stage (existing `bind_flow`) | a bind with a wrong password fails at the flow | pass 2: 0 changed |
| 5 | existing tests 3-11 | wrong LDAP password gives invalid credentials (49); the unprivileged user cannot search; the service user can | pass 2: 0 changed, outpost not recreated |
| 6 | all 12 | as above | as above |

The existing test code is reused unchanged: levels 4a, 4b and 5 select subsets of the 12 by name. Levels 1-3 need three new test modules.

## 4. Gates before a level is admitted (this is how failures get classified)

The brief asks to separate model limitation from specification deficiency, documentation gap, environment problem and evaluator
defect. That is only possible if each level is proved achievable and its tests proved able to fail. So before any model run on a level:

1. **A hand-written reference implementation passes every test on both passes.** If the reference cannot pass, the level has a spec,
   environment or evaluator defect, not a model one. The reference is kept outside the model's workspace (the same rule as now).
2. **Seeded-defect controls.** Each test must fail on a deliberately broken variant (wrong mode, wrong password accepted, container
   recreated every run). This is the "tests of the tests" already done for the 12 tests, repeated per level.
3. **The packet is generated from the spec subset and passes its static check.** Level variants become spec services such as
   `authentik_l2`, so the packet and checklist are still derived from the Prolog, not hand-edited.
4. **The documentation check:** for each operation the level needs, the docs library returns an answer (existing `retrieval_coverage.py`).
   A level that fails this is a documentation gap and is fixed or reported before it is scored.

A failed run is then classed by the first of: environment (reference also fails there), evaluator (control did not fail), documentation
(the needed page was never returned), specification (packet silent or wrong on the point), else model.

## 5. Where I would change the proposal

1. **Add a second family at levels 1 and 4.** An Authentik-only ladder cannot tell "the model can do this class of task" from "the model
   knows Authentik". Proposed second family: `technitium` (compose, API configuration of zones and records) at levels 2 and 4, and
   `step_ca` or `egress` (systemd) at level 1. Run it only after the Authentik ladder shows a boundary, and only around that boundary.
2. **Three generations are too few to call anything "consistent".** Three successes out of three leave a 95% lower bound near 44%; ten out
   of ten give about 72%. Use three to find where reliability falls, then ten at the two levels either side of the apparent boundary.
   State "consistent" in advance: for example at least two of three first-pass and three of three after five rounds at the lower level.
3. **Keep repair rounds separate from first-attempt results.** Report first-attempt, after 1, after 3 and after 5 as the brief says, but
   never merge them into one rate. Rounds are cheap at levels 1-3 and are where a boundary shows up.
4. **Level 4 is probably the boundary.** The evidence so far: 5-10% wrong API calls in drafts, and errors accepted silently as success.
   That is why 4 is split into 4a and 4b: if it fails, there is already an intermediate step.
5. **Defer the extension rule from the previous readiness report** (5 rounds with an extension to 15). At levels 1-3 five rounds should be
   ample; keep the extension for levels 4 upward.
6. **The previous scored run on level 6 stays unscheduled.** Agreed with the brief: no GPU time on level 6 while 1-5 are uncharacterised.

## 6. Prerequisites

| Need | Level | Approval |
|---|---|---|
| Offline `.deb` repository for `apt-cacher-ng` and its dependencies, built on a temporary staging guest on `pve-test-vm`, pushed into CT 921, snapshot `clean-l1` | 1 | Yes: creates and destroys a guest and downloads packages (the staging step already described in the design) |
| Snapshot `clean-l3-running` (stack up, bootstrap token set), made from a hand-written reference run | 4a-5 | Yes: runs a reference in CT 921 |
| Per-level spec services, packets, checklists, test modules, reference implementations, seeded-defect controls | all | No: offline work |
| Stand-in for the base role at level 1 (the lab roles are not in scope) | 1 | No |
| Any scored run | all | Yes: GPU (unload GLM, serve Flash-Next on Gufo) and guest executions |

## 7. Effort and runtime (estimates, to be replaced by measurements)

| L | My offline effort | Guest run | Draft generation (guess) |
|---|---|---|---|
| 1 | 6-8 h, including the package staging and reference | 1-3 min | 8-15 min |
| 2 | 3-4 h | 1-2 min | 8-15 min |
| 3 | 4-5 h | 2-4 min | 12-20 min |
| 4a | 3 h, plus the snapshot | under 1 min | 10-15 min |
| 4b | 2-3 h | under 1 min | 10-15 min |
| 5 | 3 h (tests exist) | under 1 min | 15-25 min |

Total offline effort for levels 1-5: roughly 3 working days. Draft times are guesses from the arm D and G drafts (26-30 min at level 6) and
need measuring on the first batch.

## 8. Recommended first batch

1. **Offline, no approval beyond what is in force:** spec variants, packets, test modules, references and controls for **levels 1 and 2**.
   Then run the gates in section 4. If a gate fails, fix the level, not the model.
2. **Needs approval:** staging the `.deb` repo and the `clean-l1` snapshot (level 1 only; level 2 needs nothing new).
3. **Needs approval, GPU:** three drafts each of levels 1 and 2 on Flash-Next Q4, Gufo, Claude Code, the hand-written checklist (arm D
   method), docs library on, then up to five autonomous repair rounds each. Six candidates; worst case about 6 x (1 draft + 5 rounds) x
   10-15 min, so about 6-9 h of GPU, and best case under 2 h if the drafts pass first time. Execution count: at most 36 guest runs of
   1-3 min.
4. Decide from that batch: if 2 of 3 pass first time at both levels, add level 3; if not, add intermediate tasks below the failing level.

## 9. Open questions

- Is a second family wanted from the start, or only around the boundary? (Recommended: around the boundary.)
- Should the hand-written checklist be used, or the spec-derived one? Arm D (hand-written) had half the wrong API calls of arm G
  (5.1% against 10.5%); at levels 1-3 there are no API calls, so the derived checklist can be tested there at no cost to the primary result. I would
  keep one variable at a time: hand-written for the ladder, derived checklist as a later controlled arm.
