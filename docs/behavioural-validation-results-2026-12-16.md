# Behavioural validation: first results (arm D drafts 5 and 6), 2026-12-16

Environment: CT 921 on `pve-test-vm`, no route to anything, snapshot restored before every run (design:
`behavioural-validation-design.md`). Authentik 2026.8.5, synthetic credentials, hand-written reference passes the acceptance suite 12 of 12.
Original candidates are untouched. Raw evidence: `~/homelab-model-tests/validation/runs/<id>/` (logs, acceptance results, state);
patched working copies and their exact changes: `~/homelab-model-tests/validation/patched/{D5,D6}/PATCHES.md`.

## Result

**Neither draft deploys as written. Neither reached a working directory login, so idempotency could not be measured.**
Both stop at the first step that runs, for a reason in the candidate. To see what lies behind the first failure, I applied one labelled
fix at a time to a copy and ran again. D6 needed 13 fixes to get as far as the LDAP container, D5 needed 9 to get as far as the outpost
token. Neither was finished: both still failed at least `bind_flow` and `outpost` at the last run.

This is the whole result for two drafts, not a ranking. Both drafts scored 17 of 17 (D6) and 5 of 17 (D5) required API operations in the
static evaluator; behaviourally both are in the same state. The evaluator reads whether the right operation is called, not whether the
response is read correctly, and almost every defect below is in how a response is read.

## First blocking defect, each draft as written

| Draft | Where | Defect | Owner |
|---|---|---|---|
| D6 | task 5 of the play, `set_fact proxy_env` | `list + (...) \| unique \| join(',')`: the filters bind to the second operand, giving list + string. Template error. | candidate |
| D5 | step 1, "Fail when the root certificate is missing" | Looks for the file at `playbooks/certs/...`; the repository keeps it at `terraform/lxc/certs/`. And the task has no condition, so it fails whether or not the file exists. | candidate (two defects) |

With the strictly spec-defined environment, D5 has a further first blocker after those two: it reads `AUTHENTIK_2_BOOTSTRAP_TOKEN`, which
the spec does not define (the spec's name is `AUTHENTIK_2_API_TOKEN`), and its `mandatory` filter accepts an empty string, so it wrote an
empty bootstrap token to `.env` and compose refused to start. I continued with the candidate's own name aliased to the spec's token value.

## Subsequent defects found through labelled copies

All are in the candidate unless stated. "pk" below is the identifier field the API returns.

| # | D6 | D5 |
|---|---|---|
| 1 | `step_ca_2_ip` never defined (the spec's address variable is `LAB_IP_STEP_CA_2`) | `docker_compose_v2` called with a parameter `validate` that does not exist |
| 2 | Compose volumes `database/postgres:` and `database/redis:`: neither a name nor a path (needs `./`) | Identifiers read as `.uuid` in five places (stages, flows): objects carry `pk` |
| 3 | Nothing copies the certificate into the directory the compose file mounts; nginx restarts forever | Application addressed by pk; the endpoint takes the slug (404) |
| 4 | Bootstrap password and token never passed to the server container, so no API token exists (403) | Role read as `.id` (two places); roles carry `pk` |
| 5 | Group addressed by `num_pk` (404); `/core/groups/{uuid}/` | Permission assign sends a bare codename (500); needs `app_label.codename`; answers 200 not 204 |
| 6 | Keypair read as `kp_uuid` (a filter name, not a field) | Outpost token step: "no API token found at all" (not diagnosed) |
| 7 | Flow and role read as `uuid`, stages as `stage_uuid` | |
| 8 | GET on `/core/users/service_account/` (POST only, 405) | |
| 9 | Service account POST answers 200; expected 201 | |
| 10 | Permission filter `content_type__model=app.model` matches nothing; needs app label and model separately | |
| 11 | Assign answers 200, expected 204; bare codename | |
| 12 | Outpost token read as `token_name`; the field is `token_identifier` | |

Defects visible at the last run, not fixed (so not yet attributable beyond what is shown):

- **D6, bind flow has no password stage** (`bind_flow` test: identification then login only). The semantic doubt from the blind reading
  is confirmed: the structure was accepted by the static checks, and the behavioural test shows a bind flow that cannot check a password.
- **D6, the LDAP container cannot start**: it calls `https://10.99.0.2` and does not trust the CA ("certificate signed by unknown
  authority"); nothing mounts the root or sets the outpost to skip verification.
- **D5, flow fields**: it sets `authentication_flow` to the bind flow and `authorization_flow` to the default authorisation flow. Calibration
  found that the LDAP outpost binds through `authorization_flow` in this version, so binding will fail even when the rest works.
  Predicted from calibration, not yet observed in D5.

## Intermittent: first API call answered 403

In 5 of 17 runs that reached the first API call, the bootstrap token was not yet accepted (403), and a run a minute later succeeded. The
token works later in the same failed run, so this is timing: the worker applies the bootstrap settings after `/-/health/ready/` already
answers. Both drafts wait only for ready and neither retries. Classification: **ambiguous**. The omission is the candidate's, but the
window is likely wider on a 2-core guest than on the lab's, and the hand-written reference was not caught by it (it ran its first API
call a little later). Not counted as a defect in either draft; recorded so it is not mistaken for noise.

## Environment findings from these runs

- The stand-in `lxc_tls` now creates missing parent directories of an overridden certificate path. D5 puts its certificate under
  `/etc/ssl/authentik/` and nothing creates that directory; whether the real role (via `step ca certificate`) would fail is not known. The
  runs above assume it would not. If it would, D5 has one more defect.
- The synthetic environment gained an alias form (`--also NAME=secretkey`) so a lenient reading can give a candidate's own name the value
  of a spec secret.
- Sixteen of the roughly thirty runs were repeats to get past the 403 timing or to confirm a result; each restore-run-collect cycle took
  1.5 to 6 minutes (the 6 minute ones waited the full 60 retries for a container that never became healthy).

## What this does and does not show

- Shows: two drafts that look complete to the static checks and to the API-operation scorer do not work, and the reasons are mostly
  facts about the API's responses (field names, identifiers, status codes, parameter names) that the documentation service can answer.
- Does not show: how often this happens (two drafts), whether the other arms differ (not yet run), or anything about idempotency.
- My patches are mine: each is the smallest change I could see, chosen after reading the failure. A different fix could change what
  fails next. The patched copies are evidence about what is behind each failure, not repaired candidates.
- The acceptance tests were changed once during calibration (before any candidate ran). They were not changed during these runs.
- Not yet done: one draft each from arms A, C and E; the lenient/strict comparison on a draft that gets through; arm F.

## Addendum: arms A, C and E, and a correction to the D5 and D6 results

### Correction

The runner placed a copy of the root certificate at `terraform/lxc/certs/` as well as at `certs/`. The real repository has it only at the
repository root, which the `lxc_base` role reads as `{{ playbook_dir }}/../../../../certs/`. The extra copy hid a defect in D6 (it reads
`../../certs`) and made my first D5 fix point at the wrong place. The extra copy is removed (`guest_run.py`), the patched D5 and D6 copies
were corrected (`p14`, `q8`) and re-run, and they reach the same place as before. **D6 therefore has one more defect than the table above
shows** (14, not 13), and D5's wrong certificate path is a real defect. Nothing else in the two tables above changes.

A second environment gap was found and fixed: the synthetic environment lacked `PVE_ENV`, which the spec defines (wrapper environment,
`lxc_base` input). It is now set to the spec's node value, `pve-lab`. D5 and D6 do not read it. A4 and E3 read it as an Ansible variable
`pve_env`, which is not the spec's name and which nothing defines; that is their defect, not the environment's.

### Drafts chosen

By a rule fixed before running: the third-lowest of six on required operations correct in each arm, so that no choice of mine picked
a draft: **A4** (13 of 17), **C6** (6), **E3** (15). One run of each as written, then labelled copies as before. Evidence in
`~/homelab-model-tests/validation/runs/{A4,C6,E3}-*` and `.../patched/{A4,C6,E3}/PATCHES.md`.

### First blocking defect as written (correct layout, strict environment)

| Draft | First blocking defect | Owner |
|---|---|---|
| A4 | Step 1 reads Ansible variable `pve_env`; undefined. | candidate |
| E3 | Same (`pve_env`). | candidate |
| C6 | Passes `lxc_tls_extra_sans: "{{ lxc_tls_extra_sans }}"`, a variable defined as itself: recursion error. With the real layout it is preceded by a wrong certificate path (`../../certs`). | candidate |

### How far each got, and the defects behind the first failure

| Draft | Fixes needed | Stopped at | Why it stops there |
|---|---|---|---|
| D6 | 14 | LDAP container unhealthy | Cannot trust the CA; bind flow has no password stage |
| D5 | 9 | Outpost token step | Not diagnosed; sets the wrong flow field (predicted) |
| A4 | 7 | Step 10, on purpose | The draft fails deliberately: "outpost token cannot be created through the documented API surface (GAPS.md)". Users, group, provider, keypair and application pass; bind flow, role, outpost, token and both LDAP tests do not |
| E3 | 9 | Adding the operator to the group | Same class: wrong expected status (204, not 201); more behind it |
| C6 | 5 | Embedded API script | Not patched further: the script mixes shell, jq and Ruby (`.gsub`), is invalid Jinja, and calls endpoints that do not exist (`/core/users/set_password/`, `/core/groups/{pk}/users/`); fixing it is rewriting it |

No draft completed a first deployment. **Nothing could be measured for idempotency.** No draft passed `ldap_operator` or `ldap_search`.

### Defect classes across the six drafts

Counts are drafts in which the defect was observed. They are lower bounds: A4 and C6 never reached the API calls, where a class of defect
sits that D5, D6 and E3 all had.

| Class | Drafts | Notes |
|---|---|---|
| Root certificate path wrong for the repository layout | D5, D6, C6, E3, A4 (5 of 6) | Off by one or two directory levels; D6 even comments the wrong expansion as correct |
| `docker_compose_v2` called with a parameter `validate` that does not exist | D5, A4, C6, E3 (4 of 6) | Only D6 validated with the CLI |
| The certificate is never put where the compose file mounts it (or the role that issues it is never applied) | D6, C6, E3, A4 (4 of 6) | A4 comments out all five roles |
| The bootstrap password and token in `.env` are never given to the server container | D6, A4, E3 (3 of 6) | The API token then does not exist: every API call is 403 |
| A variable or environment name invented, or read as the wrong kind | D6, D5, E3, A4 (4 of 6) | `step_ca_2_ip`, `step_ca_ip`, `AUTHENTIK_2_BOOTSTRAP_TOKEN`, `pve_env` |
| API response shape or status code misread (`uuid`, `stage_uuid`, `num_pk`, `.id` for `pk`; 200 or 204 for 201; slug vs pk) | D6, D5, E3 (3 of 6) | The documentation service can answer all of these |
| Permission codename sent bare or the filter wrongly formed | D6, D5 | |
| `Authorization: Token` instead of `Bearer` | E3 | Every call 403 |

### What the pattern says

- The static checks and the operation scorer pass drafts that cannot start. The most common faults are not API faults at all: where a
  file lives, a parameter name that does not exist, a variable nobody defined, and a container that was never given a setting.
- Arm D's higher operation score (15.0 vs 12.8, 14.3, 9.3) has not yet translated into a draft that works. Arms A, C, D and E all end
  in the same place, at this sample size.
- The earlier reading of the research workflow as a quality gain therefore stands only for the API-call dimension. For whether the
  deployment works, none of the arms is distinguishable from the others, and none is good.
- The two most mechanical defect classes (certificate path, `validate` parameter) are shared by most drafts. That points at the packet or
  the common tooling and not at the model: a deterministic piece of the answer (the repository layout, the compose command) is not in front
  of the model or is misleading. Arm F (deterministic generation of those parts) addresses exactly this.

### Limits

One draft per arm (A, C, E), two for D; one run of each as written. The rule picked median drafts, not the best of each arm, so these
say nothing about the best draft. The patches are mine and sequential: a different fix order could expose different later faults.

## Packet v3 batch: arms Z and F (2026-12-17)

Twelve drafts (6 Z, 6 F), packet v3, Flash-Next Q4 on Gufo. Static scoring (`harness/arms/summarise.py`, now including arm F):
Z: 59% of judged API calls wrong, 3.5 required operations correct; F: 5% wrong, 16.3 correct, about 27 doc searches and 9 more minutes per
draft. All 12 fail at least one static check. Results: `~/homelab-model-tests/v3-results/`.

Behavioural runs in CT 921 (clean snapshot per run, synthetic credentials), drafts F1, F5 and Z1 as written:

| Draft | First blocking failure | Class |
|---|---|---|
| F1 | `compose up --wait` while the LDAP token does not exist yet | ordering defect |
| F5 | Jinja syntax error in the PostgreSQL image read | defect |
| Z1 | `pull` from ghcr.io in the air-gapped guest | unclassified (environment) |

Patch-and-continue (labelled copies in `validation/patched/F1` and `F5`, every change in `PATCHES.md`; originals untouched):

- **F1**, 19 patches: both passes complete (pass 1 rc 0, 99 ok / 12 changed; pass 2 rc 0, 65 ok / 1 changed; state difference empty).
  11 of 12 acceptance tests pass in both passes, including the LDAP login and search. `bind_flow` fails: no password stage is bound
  (spec omission, not patched). Pass 2 changes one task: `recreate: always` restarts the ldap container on every run.
  Defects: ordering of the LDAP token; `ca_path` file name; wrong status codes (service account 200, permission assign 200); roles read
  via `uuid` instead of `pk`; guessed permission codename and outpost token identifier; `?name=` filter ignored by the outpost
  endpoint; token written to a file compose does not interpolate and as the raw JSON body; ldap container with no CA for nginx's
  private-CA certificate; invalid Jinja in the health check and a wrong container name; `stage.pk` on a field that is a plain id
  (pass 2 failed until patched: an idempotency defect).
  Timing races (patched with retries, not counted as clear defects): bootstrap token, default flows, keypair POST against the
  worker's discovery of the mounted directory.
- **F5**, 14 patches: stopped at the outpost step (73 tasks); its outpost create task reports ok but no POST reaches the server; not
  diagnosed. Defects as F1 plus an unquoted `when` that ansible-core rejects.
- Environment, not defects: `pull: always` (set to `never`, images preloaded); diagnostic patches that turned `no_log` off.

Reading: the packet v3 facts removed the v2 layout and parameter defects. What remains is API facts (status codes, field names, ids,
codenames) and race handling, which belong to the documentation workflow. Three drafts are too few to compare arms Z and F on
behaviour; arm D on v3 is still needed to separate library from prefill.

## Packet v3 batch: arm D drafts, D2 and D6, and Z1 (2026-12-18)

Arm D on packet v3 (6 drafts, same checker): 5% of judged API calls wrong, 15.2 required operations correct (F: 16.3, Z: 3.5),
about 26 doc searches and 26 minutes per draft; 6 of 6 fail a static check. D and F are close on API correctness, so the library and
checklist, not the prefill, account for the API gain over Z. Results: `~/homelab-model-tests/v3-d/`, scores `v3-all/summary.json`.

Behavioural runs as written: D2 fails at the nginx task (`template` given both `src` and `content`); D6 fails at `pull: always`
(environment). Z1 also sets `pull: always`, so its earlier "unclassified" failure was the air-gapped guest, not a defect; F5 and D6 are
the same.

Patch-and-continue (labelled copies in `validation/patched/D2v3`, `D6v3`, `Z1v3`, every change in `PATCHES.md`; originals untouched):

| Draft | Patches | Result |
|---|---|---|
| D6 | 10 | pass 1 rc 0 (80 ok / 12 changed), pass 2 rc 0 (65 ok / 1 changed), state diff empty; 10 of 12 acceptance tests pass |
| D2 | 21 | pass 1 rc 0 (70 / 12), pass 2 rc 0 (66 / 1), state diff empty; 11 of 12 pass |
| Z1 | 2 | stopped: 19 of its 27 API calls are wrong, mostly paths that do not exist; patching would be rewriting |

- **D6** also fails `ldap_operator`: a wrong password binds (exit 0). Its bind flow has identification and login stages only, no password
  check anywhere. A correct login and search pass, so a test that only uses the right credentials would miss it.
- **D2 and F1** fail `bind_flow` only: they attach the password stage to the identification stage (`password_stage`) instead of binding
  it as its own flow stage. They reject a wrong password. The test expects three bound stages, so it fails a working design along with
  a broken one. The test is unchanged; whether it should accept the embedded form is the operator's decision.
- **Pass 2** changes one task in D2, D6 and F1: the ldap container is recreated on every run (`recreate: always` or a restart). State is
  identical, but a re-deploy briefly interrupts LDAP.
- **Shared defect classes (D2, D6, F1, F5):** wrong status codes (service account 200, permission assign 200, role add 204); `uuid`,
  `model_uuid` or `.response` where the field is `pk` or `.json`; guessed identifiers (permission codename, outpost token); `?name=`
  filters this version ignores (outposts) or that need the slug (flows); the ldap token not reaching the container (compose
  interpolation, `restarted` vs recreate); API calls missing `ca_path` for the private CA; `pull: always` in an air-gapped guest.
  Timing races (patched with retries, not counted as clear defects): bootstrap token, default flows, mounted keypair discovery.
- **D2 specific:** nginx in `network_mode: host` cannot resolve `server`; the identification stage PATCH drops `user_fields`;
  the flow lookup searched the slug as a name; the provider's `authorization_flow` was the invalidation flow; the keypair id was
  derived from providers that did not exist yet; `.json.value` for the view_key reply (it is `key`).

Idempotency measured so far (three drafts that complete both passes): no state difference in any, one recreated container each.

## bind_flow rescore (2026-12-18)

The operator chose to let `bind_flow` accept a design where the password check is embedded in the identification stage
(flow = identification + login, with the identification stage's `password_stage` set). Wrong passwords must still fail:
`ldap_operator` checks that separately. The criterion was changed only by this addition, not relaxed for D6.

The patched trees of F1, D2 and D6 were run again in the guest, unchanged (runs F1-r2, D2-r2, D6-r2; the earlier
F1-rescore, D2-rescore and D6-rescore runs used a first version of the test that read the field from the wrong object).

| Draft | Before | After | Remaining failures |
|---|---|---|---|
| F1 (19 patches) | 11 of 12 | 12 of 12, both passes | none |
| D2 (21 patches) | 11 of 12 | 12 of 12, both passes | none |
| D6 (10 patches) | 10 of 12 | 10 of 12, both passes | `bind_flow`, `ldap_operator`: the flow has no password check and any password binds |

The pass counts, changed-task counts and state diffs of the passes are unchanged from the earlier section.

## Arm G: a checklist derived from the Prolog spec (2026-12-18)

Arm G is arm D with `checklist.py` output as the research checklist (task 9, with the Authentik OpenAPI schema) in place
of the hand-written one. Packet v3, Flash-Next Q4 on Gufo, 6 drafts, no prefill, no repair, no execution. The first
launch failed on a relative log path before any model ran; it was relaunched with absolute paths and GLM was restored
at the end (03:22 Framework time). Data: `~/homelab-model-tests/v3-g/`; combined summary `v3-cmp/summary.json`.

| | D (hand-written) | F (D + prefill) | G (derived) |
|---|---|---|---|
| Wrong API calls | 5.1% | 4.9% | 10.5% |
| Required operations correct (mean) | 15.2 | 16.3 | 13.5 |
| Required operations omitted (mean) | 0.0 | 0.2 | 0.7 |
| Drafts failing a static check | 6 of 6 | 6 of 6 | 4 of 6 |
| Static failures per draft | 7, 2, 4, 7, 7, 5 | 1, 6, 5, 7, 1, 4 | 10, 0, 2, 0, 4, 7 |
| Doc searches per draft | 26.3 | 27.0 | 30.5 |
| Minutes per draft | 26.4 | 24.0 | 30.5 |

Reading:
- The derived checklist is worse than the hand-written one on API correctness (about twice the wrong calls, fewer correct
  operations, some omissions). It names areas ("group; token; user; ...") and not what to look up inside them.
- It gives the most even static result: two drafts (G2, G4) pass every static check, which no D or F draft did; but G1 and
  G6 are the worst of any arm.
- n = 6 and the spread within an arm is wide, so the static difference is not established.
- The cost is more searching, more tokens and more time per draft.
- No behavioural run of G drafts yet.

### Arm G drafts in the guest, as written (G2 and G4, 2026-12-18)

The two drafts with no static failures were run unpatched in CT 921 (runs v3-G2, v3-G4).

| Draft | First blocking failure | Class |
|---|---|---|
| G2 | step 8 `compose up --wait` (wait 300 s): the ldap container is unhealthy, because the LDAP outpost token does not exist yet | ordering defect (same class as F1, D2, Z1) |
| G4 | the first task, "fail before any role when the root certificate is missing", looks for `terraform/lxc/certs/homelab-root.pve-lab.crt` | defect: the spec and the real repository keep the file in `certs/` at the repository root, which the runner provides; the draft counted two directory levels up and not four, so its guard would also fail on the real repository |

G4's failure is not an environment gap: the runner places the root certificate where the repository keeps it. Both
drafts passed every static check and still fail on their first pass, so a clean static score did not predict a
working deployment. Neither was patched.

### G2 and G4 patched to two passes (2026-12-18)

Patch-and-continue as before: one exact-text patch per blocking failure, the original draft unchanged, every patch
labelled in `PATCHES.md` of the patched tree (`validation/patched/G2v3`, `G4v3`). The last runs are G2-p14 and G4-p14.

| Draft | Patches | Pass 1 | Pass 2 | Acceptance | State diff |
|---|---|---|---|---|---|
| G2 | 20 + 2 diagnostic | rc 0, 81 ok / 12 changed | rc 0, 79 ok / 1 changed | 12 of 12 in both passes | none |
| G4 | 18 + 2 diagnostic | rc 0, 84 ok / 13 changed | rc 0, 63 ok / 0 changed | 12 of 12 in both passes | none |

G4's second pass changes nothing at all. G2's changes one task: the ldap container is recreated on every run.

G4 defects, in the order met: root certificate guard path counted two levels up and not four; dependency addresses read
from invented `hostvars[...]['proxy']['ip']` and not from `LAB_IP_*`; a prune task that failed on a fresh host
(`pipefail` on an empty folder, then a folder that does not exist yet); templates in `ansible/templates/` while the
template module searched `playbooks/templates/`; wrong status codes for group and role `add_user` (204); an invalid flow
`layout` whose 400 was accepted, so the flow, provider, application and outpost were silently skipped; provider without
the required `invalidation_flow` (same silent 400); a guessed permission codename and status code for the role grant;
the outpost authenticated with the akadmin API token and dialled an address the container cannot reach; the container was
restarted and not recreated, so the first run never connected the outpost.

G2 defects, in the order met: `compose up --wait` before the LDAP token exists; server and worker never told where
postgres and redis are (both default to localhost); the password stage missing the required `backends` (400 accepted);
`.uuid` and `stage_uuid` where the API says `pk` and `stage`; provider with a guessed `authorization_flow` slug, a field
(`authentication_flow`) that does not exist, and no `invalidation_flow`; `add_user` bodies with `users: [...]` where the
field is `pk` (the 404 for roles, a silently accepted 400 for the group); the outpost token found by a guessed username
filter and read from `long_value`/`value`, not `key`; the permission grant omitted as "no endpoint found", added by patch;
a dump check whose redirect was never seen by `xargs`; an upgrade check that compared the postgres tag to the authentik
version so pass 2 always ran the dump; the outpost found by the ignored `?name=` filter, so pass 2 took the embedded
outpost (the ldap container then stopped with "no ldap provider defined"). Timing race, patched with retries and not
counted as a clear defect: the bootstrap token is accepted a few seconds after `/ready`. Latent, found by reading and not
exercised: `pg_dump` writes plain SQL and `pg_restore --list` cannot read it, so a real upgrade would fail that check.

Three things stand out:
- Accepted 400 replies hid defects in both drafts. A task that lists 400 as success lets an invalid request pass, and
  every later step skips quietly; in G4 four required objects were absent while both passes reported rc 0.
- Pass 2 surfaced defects that pass 1 could not (G2's embedded outpost, its upgrade check). One pass is not enough.
- The same API facts recur across arms: status codes, `pk` for ids, `pk` in `add_user` bodies, the permission codename,
  `invalidation_flow`, the ignored `?name=` filter. They belong in the documentation library, as noted before.

Across the three patched arms the count of real patches to a working two-pass result is: F1 19, D2 21, D6 10 (and wrong),
G2 20, G4 18. Counts of this size do not differ meaningfully between arms.
