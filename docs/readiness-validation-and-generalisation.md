# Readiness: behavioural validation, arm F, checklists, generalisation (2026-12-16)

Written for the operator. Offline preparation only: no GPU use, no production access, nothing executed against Authentik
or the lab. Everything below is on branch `task/eval-framework-2026-12-15` (not pushed).

## 1. Behavioural validation: environment and decisions

**Update, later on 2026-12-16:** the operator confirmed `pve-test-vm` as the environment. See "Decision 2026-12-16" at the end of the design: it
is up, already holds the lab's docker template, and has no isolated network (every zone is a lab VLAN). The QEMU option, the kvm group
change and the production image copy below are withdrawn; what is needed instead is in the decision section (an isolated SDN zone, a validation
guest and a temporary staging guest, all on that node).

Full design: `docs/behavioural-validation-design.md` (revised today). What changed:

- **The environment I proposed last time does not meet your isolation rule.** `pve-test-vm` shares the lab VLANs (your note of
  2026-12-10, and the Wazuh leak), and VM 113 runs on a production node. It qualifies only with an SDN zone that has no uplink
  and a recorded test that production addresses are unreachable.
- **Best candidate now: a QEMU/KVM guest on the Framework with no network device.** `/dev/kvm` exists. QEMU is not installed and
  `steve` is not in the `kvm` group, so two system changes are needed. A guest with no NIC cannot reach anything; files go in and
  out as disk images.
- **Built and tested offline** (stand-ins only, nothing run against a real Authentik):
  - `validation/acceptance.py`: 12 independent, read-only tests (users, group membership, keypair, bind-flow stage order,
    provider, application, role, outpost health, token read-back, LDAP bind with right and wrong password, LDAP search as the
    service user versus the operator, no extra objects). Results are pass, fail or blocked (could not be asked), with evidence;
    no secret is recorded. Five tests of the tests, including a wrong stage order, a missing group member and a privilege leak.
  - `validation/synthetic_env.py`: random credentials for exactly the variables the spec defines. A candidate that reads any
    other name stops there (the first blocking defect); a lenient second pass adds the names so later defects are still seen.
- **Not built:** the guest image, the five stand-in roles (`lxc_tls` needs a real one), the candidate runner, the idempotency diff.
  These need the environment decision first.

**Decisions I need from you**
1. Where it runs: QEMU on the Framework (recommended), or `pve-test-vm` with an isolated SDN zone, or something else.
2. Whole playbook with stand-in roles, or only the Authentik steps lifted out. My suggestion: whole playbook for D5, D6 and one
   each of A, C and E first, to see how far the stand-ins can be trusted.
3. Approval to install `qemu-system-x86` and add `steve` to `kvm` on the Framework (a system change), or another route.

## 2. Prerequisites and approvals

| Item | Why | Approval |
|---|---|---|
| QEMU and `kvm` group on the Framework | the guest | yes (system change) |
| Guest base image: Debian 13 with Docker, `ldap-utils`, Python and Ansible 2.22.1 | candidates need them and the guest has no network | yes: a download through the lab proxy and a read-only look at the production template |
| Authentik 2026.8.5, PostgreSQL, Redis, nginx images by digest | the application | yes: `docker save` from a production CT (read-only production access) |
| A correct reference setup, written by hand | calibrates the tests | no (offline work) |
| Role stand-ins | whole-playbook runs | no (offline work) |
| 6 to 8 GiB of Framework memory per run | the guest | yes, and never while a model load is pending |

## 3. Time and resources

- Calibration (the reference setup against real Authentik, fixing test defects): a day of work, a few hours of guest time.
- Each candidate: restore snapshot (under 1 minute), first start of Authentik (2 to 4), strict run (3 to 6), lenient run when strict
  is blocked (3 to 6), acceptance tests (1), second run for idempotency (3). About **15 to 25 minutes** a candidate. The 12
  candidates asked for (6 D, and A, C and E) take **3 to 5 hours** of guest time and no GPU. These are estimates, not measurements.
- Arm F inference: six runs, about **2 to 2.5 hours** (D averaged 24 minutes; F writes fewer files), GPU, GLM unloaded and restored.

## 4. Arm F: ready

- `harness/arms/run.sh` has arm F (`ARMS="F"`). It generates the deterministic files with `generate.py` (task 9: 15 files; `check.py`
  fails them only on the four model-owned items: contract, smoke test, playbook, GAPS) and puts them in the output folder as a
  separate commit.
- The builder is told in two places: a section at the end of PACKET.md ("Files already written for you", with the list and what
  is left to write, replacing the matching "Produce" entries) and a paragraph after arm D's instruction
  (`harness/arms/research-generated.md`: arm D's text unchanged, plus one paragraph). A test checks the added paragraph gives
  no answers.
- After each run the harness hashes the generated files and records which were modified or deleted (`prefill_report` in
  `result.json`). Modification is reported, not undone. Original candidates and earlier results are untouched.
- Tested in the real sandbox with Claude Code against the stand-in model (placement, listing, reporting, no stray files).
- The same evaluation applies: `apiscan.py`, `check.py`, and the acceptance tests when available. Not started: needs your GPU approval.

## 5. Checklists derived from the spec (phase 3, prototype)

`checklist.py <task> [--schema openapi.yml] [--gaps]` writes a checklist from spec facts: technologies and versions (from
`image/2`), application settings (`software_setting/2`), integration points (`depends_on`, `provides`), the carried roles and the
Ansible modules the steps imply, the steps that state an order, and the smoke test and secrets. For API areas it reads the step prose
for object names, taking the nouns from the product's OpenAPI paths. It gives topics, not answers: a test fails on any route,
method or field name.

For task 9 it covers seven of the nine areas of the hand-written checklist (API access, users and groups, roles, flows, the LDAP
provider, the application, outposts and tokens, container settings). It misses **stages and bindings** (the prose says
"identification, password, login stages", a list the noun match does not read) and **certificate keypairs** (the prose says
"keypair", the schema says certificate keypair). It adds noise ("ldap" for the outpost). Without a schema (OpenBao, Harbor, the
proxy) it derives no technologies, because those are installed from release files and roles, not images.

**Facts the spec needs to make this reliable** (printed by `--gaps`): `api_area(Service, Product, Area)`, `product(Service, Name,
Version, DocComponent)`, `requires(Step, Condition)`, `acceptance(Service, Check)`, `module_use(Service, Step, Module)`. The first two
matter most: they turn prose reading into facts, and `product/4` also lets a coverage check run before a task.

## 6. Generalisation: library coverage for tasks 3, 5, 8 and 13

Read-only searches (`harness/retrieval_coverage.py`), needs written by hand from each task's steps, top 8 results, limited to the component:

| Task | Component and version in the library | Needs found | Notes |
|---|---|---|---|
| 3 Technitium | technitium-dns 15.2.0 (the spec pins 15.2.0) | 6 of 8 | not found: session check, container environment names. Only 2 files, so thin |
| 5 OpenBao | openbao 2.7.0 | 7 of 8 | not found: the systemd service unit. Mostly files and services, little API |
| 8 Harbor | harbor 2.15.2 | 5 of 6 | not found: proxy settings. The task is mostly roles; little direct API use |
| 13 Log forwarding | no rsyslog or Squid documentation in any component | **2 of 6** | **corpus gap**: rsyslog (imfile, omfwd, maxMessageSize) and Squid access-log settings are absent; Graylog and the Docker log driver are found |

Recommended order: **3, 5, 8, then 13 after rsyslog and Squid documentation are added** (a separate corpus for task 13; the existing
one stays for comparison). Task 3 tests a different application API, which is the point. Tasks 5 and 8 are less API-heavy than task 9, so they
test whether the workflow helps with configuration, not only API calls. Each needs its own list of required operations and its own
acceptance tests, written before any run.

## 7. Methodological concerns and recommended changes

1. **Circularity in the main result.** The required-operations list, arm A's reference and arm D's checklist were all written by me
   from the same steps of the same task, so arm D's 17 of 17 partly measures how well I summarised the task. The derived checklist
   (section 5) is the remedy. Run it as its own arm for task 9 rather than replacing D, and use derived checklists on tasks I have not
   read closely.
2. **The structural score cannot tell right from plausible.** D6 and A2 pass one flow as authentication, authorization and invalidation. Only
   the behavioural test answers that. Judge the arms on behaviour when it exists and report both.
3. **Inference need not wait for validation.** The GPU is idle while the environment is built. Arm F drafts are kept unchanged and validated
   later. I recommend running F once you approve the GPU, in parallel with the environment work, so that D and F are validated together.
4. **Calibrate before judging**, with a stated correction rule: tests written without ever seeing a running Authentik can be wrong.
5. **Validation-environment deficiencies are recorded apart from candidate defects**: Ansible 2.20.1 versus 2.22.1, stand-in roles, no network.
6. **n = 6 and one model.** "Five of six perfect drafts" for D is not a rate. F stays at 6 runs as requested; more would be needed to claim "consistent".
7. **Phase 5 (model comparison) should wait** until a behavioural pass has been shown to separate good from bad drafts on this model, or it
   will rank models by a score that cannot tell them apart.
8. **The loop-guard and memory-limit changes** apply from arm D on, not to A, B and C, so comparisons across that line are cautious.

## 8. Documentation service (continued separately)

Plain-language lines, missing-path suggestions and the guidance note remain prototypes, tested offline (11 to 15 of 19 needs found).
A live measure needs a scratch index and the embedder. Not started; the live corpus is unchanged.

## What I need from you

Decisions: the environment (section 1). Approvals: system changes and downloads (section 2); GPU for arm F (section 4). Nothing has been
run, deployed or changed outside this repository.
