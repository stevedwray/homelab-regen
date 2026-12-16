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
