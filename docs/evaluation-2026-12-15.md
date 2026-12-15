# Evaluation framework rebuild and retrospective (2026-12-15)

No model was run for this except the follow-up that was already queued. Nothing was applied to any system. No output
was executed: everything below is what can be read from files.

## Withdrawn

The model and reviewer rankings from the paired repair experiment are withdrawn. 30 of its 41 first-draft FAIL lines
were checker errors, and some "successful" repairs broke working code to silence them.

## What changed

| Area | Before | Now |
|---|---|---|
| Checker (`check.py`, version 2) | a name anywhere failed; presence only | comments ignored; reads told apart from the software's own setting names; variables followed from deploy input to env file to container; playbooks found anywhere; each check is passed, failed, untested or inapplicable, at level L1 structure, L2 specification, L3 static correctness |
| Fixtures (`test_checker.py`) | none | one per confirmed false positive and false negative, including both models' broken Authentik repairs |
| Packet (version 2) | spec excerpts, partial facts beside derived ones | resolved facts first (whole dependency list, every guest, every record with port, proxy construction, which names to read or never read, LDAP base, carried fixes); reviewer's process text removed |
| Packet completeness (`test_packet.py`) | none | every cited predicate shown, nothing outside the packet referred to, every guest a record names enumerated |
| Generation (`generate.py`) | none | prototype renders the files that need no judgement |

Version 1 of the checker and packet stays on `task/scoring-2026-12-14`; recorded results are unchanged.

## Findings that matter

1. **Real defects the old checker missed:** Flash-Next's first task 9 draft never gives Authentik its database
   password under the name it reads, and no repair fixed it. Both models' repairs of a second draft interpolate a
   variable that no file defines.
2. **The old checker caused damage.** Three repairs broke Authentik to satisfy it: a renamed setting, a
   variable assembled from parts, and in the follow-up a deleted `AUTHENTIK_SECRET_KEY` (the gap list says so).
3. **Telling the reviewer which variables were made up half worked.** Over the same 7 drafts, variables nothing sets:
   11 in the drafts, 11 after ordinary review, 4 after the named review. But addresses written into code went 29, 29,
   38: several "fixes" replaced a lookup with a literal. One replaced `lab_proxy_url` with `http_proxy`, also set by
   nothing. Both are now findings.
4. **Part of this is the packet's fault.** Version 1 gave the proxy and no_proxy values as literal addresses and
   named no variable for them, and gave service tasks no "never write these literals" line.
5. **Playbooks are 40-85% of a model's output and are the part nothing verifies.** The checker establishes that names
   are present and connected, not that a step is done, in order, or correctly.

## Model comparison

Not supported. Six drafts per builder, four tasks, one run each, and both builders have at least one finding in 5 or 6
drafts of 6. The line counts are dominated by repetition: one task 13 draft gives 14 flow lines, one address list 10.
What can be said is narrower: the kinds of error differ (Flash-Next: application settings and file placement; Qwen4:
connection records and made-up variables), on samples too small to call that a property of either model.

## Deterministic generation

`generate.py` writes guest definition, node binding, inventory and flow records, network tables, env additions,
additions to existing files, policies and literal configuration, for all ten guests. For tasks 5 and 9 that is 22 and
15 files, about 180 lines, against 800-1400 lines from a model: 13-22% by volume.

- It passes every structural and specification check. This is weak evidence: generator and checker read the same facts.
- Its guest definitions and flow records match the baselines written by hand for tasks 1, 7 and 12.
- It removes the categories behind 10 of the 23 draft findings counted once per draft and check (flow records,
  stack.yaml, misplaced files).
- Playbooks, smoke tests, seed scripts and contracts cannot be generated: the spec states them as prose (`step/3`).
  Going further means structured step facts, which is a larger design question than this prototype.

## Uncertainties

- `container_setting/3` and `software_setting/2` (Authentik's own variable names) come from upstream knowledge, and
  `value(authentik, ldap_base_dn, ...)` is derived from graylog's bind string. All three were added to the spec and
  need the operator's confirmation.
- Checker v2 is new and was tuned on the same outputs it scores. Expect further errors: read the lines, not counts.
- The address rule is applied to outputs whose packet did not state it.
- Nothing has been run. Behaviour is unverified for every output.

## Recommended next overnight experiment

One variable: packet version 1 against version 2, first drafts only, no repair pass. Flash-Next, tasks 3, 5, 9 and 13,
three fresh runs per packet: 24 runs, about 6 hours at the recorded rate. Decide beforehand:

- Measure: drafts with at least one finding, by check, under checker v2; line counts not used.
- Expect a drop in made-up variables, literal addresses, dependency errors and missing flow records. No drop means the
  packet was not the cause.
- Read one task 9 playbook per arm by hand against `step/3`, since no check covers behaviour.
- Twelve runs per arm shows only large effects.

After that, a second experiment with the generated files given to the builder, which then writes only the playbook and
prose. No repair or sampling experiments until behaviour can be judged.

## Experiment 2: packet version 1 against version 2 (plan, written before any result)

Approved by the operator 2026-12-15. Flash-Next Q4 on Gufo, thinking off, Claude Code with the loop guard, one first
draft per run, no repair. Tasks 3, 5, 9, 13, three runs each per packet: 24 runs, the two packets alternating so that
both see the same conditions. Packet v1 is built at b50de44, packet v2 at f660090; the harness is identical. All 24
are scored by the checker at f660090.

- Primary measure: drafts with at least one finding, by check. Line counts are not compared.
- Expected to fall with v2: variables that nothing sets, addresses written out, dependency errors (stack.yaml),
  missing connection records. If they do not fall, the packet was not the cause.
- Also reported: finished or timed out, minutes, and a hand reading of one task 9 playbook per packet against step/3.
- Limit: 12 runs per packet shows only large effects. Some checks can favour v2 by construction (it states the
  records and names that are then checked); that is the change being tested, not evidence of better behaviour.

## Experiment 2: results

All 24 drafts finished; none timed out. Mean time per draft: v1 14.5 min, v2 13.6 min. The v2 arm was built at 63e04d9,
which is f660090 plus the plan above (no code difference). Scored with checker 3: two false failures turned up in these
drafts and were fixed after the run (a policy split across adjacent Python strings, 3 v2 drafts; `BASH_SOURCE` read as
an unset variable, 1 v1 draft). Checker 2, as planned, gives the same figures except literal spec text v2 = 3.

Drafts (of 12) with at least one finding:

| check | v1 | v2 |
|---|---|---|
| any check | 12 | 10 |
| variables nothing sets | 7 | 2 |
| addresses written out | 5 | 0 |
| connection records missing | 4 | 0 |
| files not where asked | 6 | 8 |
| stack.yaml (of drafts where it could be tested) | 3 of 8 | 2 of 5 |
| playbook content | 2 | 1 |
| container settings | 1 | 0 |
| log sources | 1 | 1 |
| output does not parse | 0 | 1 |

What this supports:

- Packet v1 was a cause of the unset variables, the written-out addresses and the missing connection records. All three
  fell as predicted. Part of this is by construction: v2 states the names, records and address rule that are checked.
- No draft in either arm had a depends_on error, so that prediction was not tested. The stack.yaml findings were a
  missing empty `apt_cacher_host`.
- "Files not where asked" is mostly misplacement: files written without the `terraform/lxc/` prefix or under
  `additions/` (v1 13 files in 4 drafts, v2 26 files in 7). Never written at all: `guests.yaml` only (v1 3, v2 2).
  Task 3 was misplaced in 1 of 3 v1 drafts and 3 of 3 v2 drafts. Both packets give the same path table, so the cause
  is unknown. Misplaced files also leave some checks untested, mostly in v2.
- 12 drafts per arm, in groups of 3 by task, shows only large effects.

### Hand reading: task 9, first draft of each packet, against steps 1-11

Judged by reading; nothing was run except the `environment` test below.

| | v1 r1 | v2 r1 |
|---|---|---|
| LDAP base DN | `dc=lab,dc=local` (wrong) | as resolved in the packet |
| Downloads by the certificate role use the proxy | no proxy set | set under the role's `vars:`, which has no effect |
| unattended_upgrades applied last (step 11) | no, listed under `roles:` | yes |
| Database dump before the certificate role (4 before 5) | no | no |
| API steps 9-10 | endpoints and fields that do not look like authentik's | the same, and one task gives an IP address as `ca_path` |
| nginx on 9443 (step 7) | mapped to 443 | yes |

Neither playbook would complete steps 9-10. The packets name what the API steps must create but give no API
reference, so this is not a difference between packets. The judgement about authentik's API is from general
knowledge, not tested.

Two defects the checker does not see, counted over the 18 task 3, 5 and 9 drafts:

| | v1 (of 9) | v2 (of 9) |
|---|---|---|
| `environment:` under a role's `vars:` (tested locally: sets nothing) | 1 | 3 |
| unattended_upgrades in `roles:`, so it runs before the tasks | 3 | 2 |

### Known test failure

`test_each_known_good_output_passes_the_checker` (harness) fails: the hand-written task 1 baseline writes guest
addresses out, which the address check added in 10e8bd3 rejects. It fails with and without checker 3.

## Checker 4 (same day, no new drafts)

The v2 results above stay as the comparison baseline: the drafts and the checker 2 and 3 scores are archived read-only
in `~/homelab-model-tests/baseline-packet-v2/`, and the code is tagged `packet-v1`, `packet-v2`, `checker-v2`,
`checker-v3`, `checker-v4`.

Added: `environment` settings that set nothing, execution order against the numbered steps, duplicate YAML keys, and
misplaced files reported apart from missing ones and read for content wherever they are. Which `environment` forms
work was tested with ansible-core 2.22.1: under `vars:` nothing happens, the keyword on `include_role` is an error,
`apply:` and `import_role` work.

| drafts (of 12) | v1 | v2 |
|---|---|---|
| execution order | 5 | 2 |
| environment that sets nothing | 1 | 3 |
| files misplaced | 5 | 8 |
| files never written | 1 | 1 |
| any finding | 12 | 10 |

- Order: updates applied before the other tasks (v1 3, v2 2 drafts); secrets checked after the roles, or never (v1 3,
  v2 1). No prediction covered order, so the difference is an observation.
- Misplaced files passed or failed their content checks like any other. stack.yaml can now be judged in all 9 guest
  drafts per arm: findings v1 3, v2 2 (checker 3 judged 8 and 5).
- The `lxc_tls` setting under `vars:` is commoner in v2. The packets say to set the proxy "on the entry of each role"
  without saying how; that wording is worth fixing.

### The known-good examples were not good

The failing test stopped at task 1; task 7 failed too. Task 1 wrote addresses out and had a role listed among tasks,
which Ansible cannot load. Task 7 had two `vars:` blocks, so most of its variables were never defined, and it
applied updates before its own tasks. Both are repaired and all three are now syntax-checked. They remain fixtures:
nothing has run them.

## Version-matched documentation

The authentik project publishes its API schema per release. The 2026.8.5 file (613 paths) was fetched once from
`raw.githubusercontent.com/goauthentik/authentik/version/2026.8.5/schema.yml`. `apidocs.py` checks a playbook's calls
against it. Task 9, first drafts:

| | calls read | wrong |
|---|---|---|
| packet v1 (3 drafts) | 42 | 21 |
| packet v2 (3 drafts) | 37 | 21 |

Every draft has wrong calls: paths that do not exist, methods the path refuses, missing required fields, and fields it
does not have (which the server would silently ignore). This confirms the hand reading. A call that passes is not
shown to be right: values and order are not checked, and calls built by scripts at run time are not seen.

`reference/authentik-2026.8.5-api.txt` is the cut for steps 9 and 10: 28 operations, about 12 KB against a packet of
about 40 KB. It is not in any packet yet. What the schema does not say, and the reference therefore lacks:

- the order of the calls, and which default flows and stages already exist;
- the permission name for directory search, and how an outpost's token is found.

Those need a short prose note checked against a running 2026.8.5, not written from memory.

Other sources, not fetched or verified: Harbor publishes a swagger file per release and Technitium an API document in
its repository; Graylog and OpenBao serve a description from a running instance; `ansible-doc` gives module
parameters for the installed version. The lab's `docs-rag` server indexes only this lab's own repository, which the
builder must not see; a separate collection on the same server could hold product documentation. A file in the packet
is simpler and keeps the builder without network access.

## Proposed next experiment (needs approval)

1. Packet v3: packet v2 plus the API reference and the checked prose note. Six new task 9 drafts, about 1.5 h of GPU
   time, against the three v2 drafts. Measure: wrong calls, then the other checks.
2. Then run it: start authentik 2026.8.5 in throwaway containers, run steps 9 and 10 of each draft against it, and
   test an LDAP bind as ldapservice. This is the first test of whether anything works. It runs model-written code, so
   it needs a disposable place with no route to the lab.

## Tables

Produced by `harness/retro.py` from `harness/rescore_all.py`. In the review tables "Qwen4+names" is the follow-up.

### Findings in first drafts, by check

| check | Flash-Next | Qwen4 |
| --- | --- | --- |
| addresses from variables | 20 | 29 |
| flow records | 1 | 16 |
| variables are set | 2 | 9 |
| stack.yaml | 2 | 4 |
| container settings | 4 | 0 |
| files | 2 | 0 |
| playbook content | 0 | 1 |
| total | 31 | 59 |

### Drafts with at least one finding, by check (one cause printed many times counts once)

| check | Flash-Next (of 6) | Qwen4 (of 6) |
| --- | --- | --- |
| addresses from variables | 2 | 3 |
| flow records | 1 | 2 |
| variables are set | 2 | 3 |
| stack.yaml | 2 | 4 |
| container settings | 2 | 0 |
| files | 1 | 0 |
| playbook content | 0 | 1 |
| any check | 5 | 6 |

### Each review: findings resolved, retained, introduced

| reviewer | builder | draft | before | resolved | retained | introduced |
| --- | --- | --- | --- | --- | --- | --- |
| Flash-Next | Flash-Next | task-03-r1 | 0 | 0 | 0 | 0 |
| Flash-Next | Flash-Next | task-05-r1 | 13 | 3 | 10 | 0 |
| Flash-Next | Flash-Next | task-05-r2 | 12 | 11 | 1 | 2 |
| Flash-Next | Flash-Next | task-09-r1 | 3 | 1 | 2 | 2 |
| Flash-Next | Flash-Next | task-09-r2 | 2 | 0 | 2 | 0 |
| Flash-Next | Flash-Next | task-13-r1 | 1 | 1 | 0 | 0 |
| Flash-Next | Qwen4 | task-03-r1 | 5 | 3 | 2 | 0 |
| Flash-Next | Qwen4 | task-05-r1 | 11 | 1 | 10 | 0 |
| Flash-Next | Qwen4 | task-05-r2 | 10 | 1 | 9 | 0 |
| Flash-Next | Qwen4 | task-09-r1 | 14 | 2 | 12 | 0 |
| Flash-Next | Qwen4 | task-09-r2 | 5 | 4 | 1 | 4 |
| Flash-Next | Qwen4 | task-13-r1 | 14 | 0 | 14 | 3 |
| Qwen4 | Flash-Next | task-03-r1 | 0 | 0 | 0 | 0 |
| Qwen4 | Flash-Next | task-05-r1 | 13 | 2 | 11 | 0 |
| Qwen4 | Flash-Next | task-05-r2 | 12 | 1 | 11 | 0 |
| Qwen4 | Flash-Next | task-09-r1 | 3 | 0 | 3 | 2 |
| Qwen4 | Flash-Next | task-09-r2 | 2 | 0 | 2 | 1 |
| Qwen4 | Flash-Next | task-13-r1 | 1 | 0 | 1 | 0 |
| Qwen4 | Qwen4 | task-03-r1 | 5 | 3 | 2 | 0 |
| Qwen4 | Qwen4 | task-05-r1 | 11 | 1 | 10 | 0 |
| Qwen4 | Qwen4 | task-05-r2 | 10 | 1 | 9 | 0 |
| Qwen4 | Qwen4 | task-09-r1 | 14 | 2 | 12 | 0 |
| Qwen4 | Qwen4 | task-09-r2 | 5 | 0 | 5 | 0 |
| Qwen4 | Qwen4 | task-13-r1 | 14 | 0 | 14 | 1 |
| Qwen4+names | Flash-Next | task-03-r1 | 0 | 0 | 0 | 10 |
| Qwen4+names | Flash-Next | task-05-r2 | 12 | 2 | 10 | 0 |
| Qwen4+names | Flash-Next | task-09-r1 | 3 | 1 | 2 | 1 |
| Qwen4+names | Qwen4 | task-03-r1 | 5 | 4 | 1 | 0 |
| Qwen4+names | Qwen4 | task-05-r2 | 10 | 1 | 9 | 0 |
| Qwen4+names | Qwen4 | task-09-r1 | 14 | 3 | 11 | 0 |
| Qwen4+names | Qwen4 | task-09-r2 | 5 | 4 | 1 | 2 |

#### Totals

| reviewer | builder | before | resolved | retained | introduced |
| --- | --- | --- | --- | --- | --- |
| Flash-Next | Flash-Next | 31 | 16 | 15 | 4 |
| Flash-Next | Qwen4 | 59 | 11 | 48 | 7 |
| Qwen4 | Flash-Next | 31 | 3 | 28 | 3 |
| Qwen4 | Qwen4 | 59 | 7 | 52 | 1 |
| Qwen4+names | Flash-Next | 15 | 3 | 12 | 11 |
| Qwen4+names | Qwen4 | 34 | 12 | 22 | 2 |

#### Introduced by a review

| reviewer | builder | draft | check | finding |
| --- | --- | --- | --- | --- |
| Flash-Next | Flash-Next | task-05-r2 | stack.yaml | stack.yaml: mismatch(apt_cacher_host,expected(''),got(['${lab_ip_apt_cacher_2}'])) |
| Flash-Next | Flash-Next | task-05-r2 | variables are set | reads NO_PROXY_LIST, which nothing sets: not in the packet or the spec, and not defined by the output |
| Flash-Next | Flash-Next | task-09-r1 | variables are set | reads LAB_PROXY_URL, which nothing sets: not in the packet or the spec, and not defined by the output |
| Flash-Next | Flash-Next | task-09-r1 | variables are set | reads NO_PROXY, which nothing sets: not in the packet or the spec, and not defined by the output |
| Flash-Next | Qwen4 | task-09-r2 | compose variables | ${AUTHENTIK_2_POSTGRES_PASSWORD} is interpolated but no environment file the output writes defines it |
| Flash-Next | Qwen4 | task-09-r2 | container settings | container server never receives AUTHENTIK_POSTGRESQL__PASSWORD |
| Flash-Next | Qwen4 | task-09-r2 | container settings | container worker never receives AUTHENTIK_POSTGRESQL__PASSWORD |
| Flash-Next | Qwen4 | task-09-r2 | variables are set | reads LAB_NO_PROXY_EXTRA, which nothing sets: not in the packet or the spec, and not defined by the output |
| Flash-Next | Qwen4 | task-13-r1 | flow records | flow record not in the spec: apt_cacher -> graylog-2 tcp/514 |
| Flash-Next | Qwen4 | task-13-r1 | flow records | flow record not in the spec: ci_runner -> graylog-2 tcp/514 |
| Flash-Next | Qwen4 | task-13-r1 | flow records | flow record not in the spec: step_ca -> graylog-2 tcp/514 |
| Qwen4 | Flash-Next | task-09-r1 | container settings | container server never receives AUTHENTIK_SECRET_KEY |
| Qwen4 | Flash-Next | task-09-r1 | container settings | container worker never receives AUTHENTIK_SECRET_KEY |
| Qwen4 | Flash-Next | task-09-r2 | compose variables | ${AUTHENTIK_2_POSTGRES_PASSWORD} is interpolated but no environment file the output writes defines it |
| Qwen4 | Qwen4 | task-13-r1 | flow records | flow record not in the spec: egress -> graylog-2 tcp/514 |
| Qwen4+names | Flash-Next | task-03-r1 | addresses from variables | address 192.168.10.66 is written out: read LAB_IP_CI_RUNNER_2 |
| Qwen4+names | Flash-Next | task-03-r1 | addresses from variables | address 192.168.20.18 is written out: read LAB_IP_STEP_CA_2 |
| Qwen4+names | Flash-Next | task-03-r1 | addresses from variables | address 192.168.20.19 is written out: read LAB_IP_TECHNITIUM_2 |
| Qwen4+names | Flash-Next | task-03-r1 | addresses from variables | address 192.168.20.21 is written out: read LAB_IP_OPENBAO_2 |
| Qwen4+names | Flash-Next | task-03-r1 | addresses from variables | address 192.168.20.22 is written out: read LAB_IP_AUTHENTIK_2 |
| Qwen4+names | Flash-Next | task-03-r1 | addresses from variables | address 192.168.20.23 is written out: read LAB_IP_GRAYLOG_2 |
| Qwen4+names | Flash-Next | task-03-r1 | addresses from variables | address 192.168.30.18 is written out: read LAB_IP_PROXY_2 |
| Qwen4+names | Flash-Next | task-03-r1 | addresses from variables | address 192.168.30.19 is written out: read LAB_IP_EGRESS_2 |
| Qwen4+names | Flash-Next | task-03-r1 | addresses from variables | address 192.168.40.18 is written out: read LAB_IP_APT_CACHER_2 |
| Qwen4+names | Flash-Next | task-03-r1 | addresses from variables | address 192.168.40.19 is written out: read LAB_IP_HARBOR_2 |
| Qwen4+names | Flash-Next | task-09-r1 | variables are set | reads http_proxy, which nothing sets: not in the packet or the spec, and not defined by the output |
| Qwen4+names | Qwen4 | task-09-r2 | container settings | container server never receives AUTHENTIK_SECRET_KEY |
| Qwen4+names | Qwen4 | task-09-r2 | container settings | container worker never receives AUTHENTIK_SECRET_KEY |

### What could be judged, over these outputs

| level | check | passed | failed | untested | inapplicable |
| --- | --- | --- | --- | --- | --- |
| L1 | ansible syntax | 43 | 0 | 0 | 0 |
| L1 | files | 41 | 2 | 0 | 0 |
| L1 | misplaced keywords | 43 | 0 | 0 | 0 |
| L1 | parses | 43 | 0 | 0 | 0 |
| L1 | secrets | 43 | 0 | 0 | 0 |
| L1 | smoke test | 37 | 0 | 0 | 0 |
| L1 | stray writes | 43 | 0 | 0 | 0 |
| L2 | addresses from variables | 25 | 18 | 0 | 0 |
| L2 | env additions | 37 | 0 | 0 | 0 |
| L2 | every guest reached by a play | 0 | 0 | 6 | 0 |
| L2 | existing lab | 43 | 0 | 0 | 0 |
| L2 | flow records | 37 | 6 | 0 | 0 |
| L2 | forwarding role | 6 | 0 | 0 | 0 |
| L2 | guests.yaml | 37 | 0 | 0 | 0 |
| L2 | literal spec text | 14 | 0 | 0 | 23 |
| L2 | log sources | 6 | 0 | 0 | 0 |
| L2 | playbook content | 36 | 1 | 0 | 0 |
| L2 | stack.yaml | 29 | 8 | 0 | 0 |
| L3 | compose variables | 21 | 2 | 0 | 14 |
| L3 | container settings | 6 | 9 | 0 | 22 |
| L3 | forbidden inputs | 37 | 0 | 0 | 0 |
| L3 | forwarding target | 6 | 0 | 0 | 0 |
| L3 | variables are set | 24 | 19 | 0 | 0 |

### All retained outputs outside the paired experiment, last state of each run

| run group | outputs | with no finding | findings | most frequent |
| --- | --- | --- | --- | --- |
| night | 4 | 0 | 45 | addresses from variables 30, flow records 12, variables are set 2 |
| qwen3-coder-next-q8-nathanw/aider | 9 | 0 | 171 | flow records 62, addresses from variables 60, files 16 |
| qwen3-coder-next-q8-nathanw/claude | 21 | 1 | 283 | addresses from variables 160, flow records 66, misplaced keywords 18 |
| qwen3-coder-next-q8-nathanw/opencode | 9 | 0 | 98 | addresses from variables 60, flow records 14, misplaced keywords 10 |
| qwen3.8-flash-next-q4-gufo__flash-nothink-gufo/claude | 9 | 1 | 66 | addresses from variables 48, flow records 12, variables are set 4 |
| qwen3.8-flash-next-q4-gufo__flash-nothink-gufo/opencode | 9 | 1 | 78 | addresses from variables 66, flow records 4, variables are set 4 |
| qwen3.8-flash-next-q4-upstream__flash-nothink/aider | 3 | 0 | 45 | flow records 17, addresses from variables 10, files 8 |
| qwen3.8-flash-next-q4-upstream__flash-nothink/claude | 3 | 0 | 64 | flow records 34, files 24, env additions 6 |
| qwen3.8-flash-next-q4-upstream__flash-nothink/opencode | 11 | 0 | 115 | addresses from variables 61, flow records 44, variables are set 5 |
| qwen4-35b-a3b-q8-gufo-mtp__qwen4-nothink-gufo/claude | 6 | 0 | 47 | addresses from variables 41, flow records 5, variables are set 1 |
| qwen4-35b-a3b-q8-gufo-mtp__qwen4-nothink-gufo/opencode | 5 | 1 | 51 | addresses from variables 40, flow records 8, playbook content 2 |
| qwen4-35b-a3b-q8-gufo__qwen4-nothink-gufo/claude | 9 | 1 | 84 | addresses from variables 58, flow records 23, variables are set 2 |
| qwen4-35b-a3b-q8-gufo__qwen4-nothink-gufo/opencode | 9 | 0 | 84 | addresses from variables 78, flow records 6 |
| qwen4-35b-a3b-q8-upstream/aider | 3 | 0 | 51 | flow records 25, files 16, stray writes 5 |
| qwen4-35b-a3b-q8-upstream/opencode | 3 | 0 | 34 | flow records 17, addresses from variables 8, files 7 |
| qwen4-35b-a3b-q8-upstream__qwen4-nothink/aider | 9 | 0 | 149 | flow records 50, addresses from variables 48, files 25 |
| qwen4-35b-a3b-q8-upstream__qwen4-nothink/claude | 23 | 0 | 287 | addresses from variables 150, flow records 67, files 18 |
| qwen4-35b-a3b-q8-upstream__qwen4-nothink/opencode | 8 | 1 | 79 | addresses from variables 40, flow records 26, files 9 |
| qwen4-35b-a3b-q8-upstream__qwen4-nothink__builder/claude | 6 | 0 | 72 | addresses from variables 50, flow records 11, files 8 |
| qwen4-35b-a3b-q8-upstream__qwen4-nothink__guard/claude | 8 | 1 | 66 | addresses from variables 24, flow records 13, files 10 |
| qwen4-35b-a3b-q8-upstream__qwen4-think/claude | 1 | 0 | 8 | addresses from variables 8 |
| qwen4-35b-a3b-q8-upstream__qwen4-think/opencode | 1 | 0 | 18 | flow records 11, files 5, env additions 2 |
| repair-2026-12-14 | 6 | 0 | 69 | addresses from variables 34, flow records 19, stack.yaml 4 |
| runs/qwen3.8-flash-next-q4-gufo__flash-nothink-gufo__guard__fresh/claude | 12 | 0 | 137 | addresses from variables 75, flow records 46, variables are set 4 |
| runs/qwen4-35b-a3b-q8-upstream__qwen4-nothink-sent__guard__fresh/claude | 12 | 1 | 111 | addresses from variables 50, flow records 43, variables are set 11 |
| runs/qwen4-35b-a3b-q8-upstream__qwen4-nothink__guard/claude | 6 | 0 | 54 | addresses from variables 49, flow records 2, variables are set 2 |


## Vendor documentation experiment: readiness (2026-12-15)

No model runs yet. Arms, on task 9 with Flash-Next first drafts, six each, interleaved: A packet plus the API reference;
B packet plus the documentation library; C as B plus `harness/arms/consult.md`. Baseline: the three packet v2 drafts
(same packet and Claude Code version; run before the builder memory limit was added).

Ready: `harness/docsproxy.py` and `harness/arms/run.sh` (the script itself has only been syntax-checked), the
required-operations score, 72 checker and 35 harness tests passing. On the Framework: Claude Code in the sandbox
reaches a stand-in library through the proxy; a memory limit kills an over-size process; the documentation server
answers at `https://docs-rag.lab.gibbsgreatly.xyz/mcp` with a verified certificate, so no firewall change is needed.

Blocked for B and C:

1. The live server is running code without the vendor tools (`search_vendor_docs` and `list_components` are not
   offered). Very likely cause, not proven: the post-commit deploy of `mcp-utility-stack` ran from a checkout without
   commit `1e3aefd0`. The old reindex deletes entries that are not in the repository, so the vendor index is probably
   gone as well (not checked in the database).
2. The indexed Authentik documentation (424 pages, 2026.8.5) has no API schema. It does not mention
   `/api/v3/providers/ldap` or `/api/v3/outposts`; it does cover the directory search permission and outpost variables.
   Without schema-derived pages, B and C cannot retrieve what A is given.

Limits on any result: arm A's 28 operations were chosen by someone who knew the task, so A is an upper bound for what
supplied knowledge can do; library searches count towards the loop guard; the score reads playbook calls only, and
reports how many bodies, paths and scripts it could not read.

Still to do once the library is back: the targeted retrieval assessment for task 9 (18 needs, prepared).

Baseline task 9 drafts, required operations correct of 16: 3, 1, 4. Wrong calls 21 of 37.

### Library restored; retrieval assessment (2026-12-15, evening)

With the operator's approval, `mcp-utility-stack` was redeployed from `origin/stable` (74b5e17e) with the original
corpus plus 140 pages made by `corpus_api.py` from the 2026.8.5 schema (archive sha256
`03759312b4b0c0d210c34f617e90e1741d32a7a53d0a5a45e54d4702b2c5ce3d`). Deploy: no failed tasks. Ingest: 13,535 files
embedded, 3 unchanged, none failed. The vendor index had been empty before the ingest, which confirms the loss. The
post-commit hook that probably caused it is disabled (not executable).

`harness/retrieval_task09.py`, run from the Framework through Traefik: 17 of 22 needs found within 8 results when
limited to the component, 16 unlimited. Missed: create user by API, flow bindings by API, outpost token, role
permission by API, application by API. The endpoint pages for these are in the corpus; a query written as the path
(`POST /api/v3/flows/bindings/`) finds them first, a plain-language one ranks guides or neighbouring pages higher. The
permission assignment endpoint was not found by its path words either. This is a retrieval limit, left as it is: the
pages were not reworded after seeing the results. In the failure categories of the plan these are retrieval or query
failures, not corpus gaps.

## Vendor documentation experiment: results (2026-12-15/16)

Written for the operator, who decides whether the doc service and the builder workflow change.

**Setup as run.** Flash-Next Q4 on Gufo, Claude Code 2.1.346, thinking off, profile `flash-nothink-gufo`, task 9, packet v2,
first drafts only, loop guard on, 60 minute limit, harness build `a565d67`. 18 runs, arms interleaved, all completed
(10:23 Framework clock, about 5 h 10 min). Baseline is the three existing v2 drafts. Every draft, baseline included,
was rescored with today's `check.py` and `apidocs.py` by `harness/arms/summarise.py` (per-draft output in
`~/homelab-model-tests/vendor-docs-run/summary.json`). Nothing in the baselines was changed.

### Result table

| | Baseline v2 | A: reference in packet | B: library, autonomous | C: library + instruction |
|---|---|---|---|---|
| Completed drafts | 3 | 6 | 6 | 6 |
| API calls evaluated | 37 | 108 | 33 | 168 |
| Invalid calls | 21 | 4 | 13 | 37 |
| Invalid, % | 56.8 | 3.7 | 39.4 | 22.0 |
| Required operations implemented, mean of 17 (per draft) | 2.7 (3, 1, 4) | 11.2 (4, 16, 13, 13, 16, 5) | 1.3 (1, 0, 1, 5, 0, 1) | 8.3 (6, 5, 12, 12, 15, 0) |
| Operations the text names at all, mean (upper bound) | 6.3 | 14.2 | 7.3 | 12.0 |
| Drafts with a failed L1-L3 check | 3 of 3 | 6 of 6 | 5 of 6 | 6 of 6 |
| Mean checker FAIL lines | 3.0 | 2.8 | 3.7 | 2.0 |
| Mean library calls (searches / documents) | 0 | 0 | 7.2 (3.7 / 3.3) | 26.3 (17.3 / 8.2) |
| Mean library result tokens (estimate) | 0 | 0 | 6,018 | 32,335 |
| Mean completion time, minutes | 13.1 | 14.8 | 15.5 | 21.2 |
| Loop guard fired | 0 | 0 | 1 | 2 |

"Implemented" counts an operation only when a call that `apidocs.py` can read matches the schema (method, path and a
required body field), so a draft that makes fewer calls cannot score better. Invalid % is of the calls that could be
read; it is not comparable across arms where the readable share differs (see Evaluation defects).

### What the numbers say

- **Arm A (reference in the packet) is clearly best on correctness**: 3.7% invalid calls against 56.8% for baseline and
  up to 16 of 17 operations in two drafts. Its reference was written knowing the task's operations, so it is an upper
  bound for what handing over the right pages can do.
- **Arm B (library offered, no instruction) did not change behaviour.** Five of six runs made no library call at all
  (B1, B2, B3, B5, B6 never touched it) and wrote the API from memory, like the baseline. The one run that used it (B4,
  22 searches, 20 document reads) is the only one that reached the right mechanism. Offering the tool is not enough for
  this model.
- **Arm C (instruction) made every run use the library** (24, 13, 39, 34, 40, 8 calls), and three runs (C3, C4, C5) reached
  12 to 15 of 17 operations, as high as arm A. The other three did not (6, 5, 0), and C1 and C2 made 15 and 18 invalid
  calls. Mean result: better than the baseline on operations and invalid share, worse than arm A, slower by 8 minutes.
- **Variance is large (n = 6 per arm).** The baseline-versus-A gap and the B-versus-C gap in library use are well beyond
  noise. The difference between C and A, and between runs inside C, is not established.
- **The checker's generic defects did not move.** Unset environment variables, files in the wrong place and compose
  variables with nothing to define them appear in every arm. Documentation addressed API correctness, not these.

### Failure attribution (arms B and C, plus the weak arm A drafts)

| Run | Operations | Attribution |
|---|---|---|
| B1, B3, B6 | 1, 1, 1 | Discovery failure: library never consulted. B3 made 11 invalid calls from memory (`/flows/definitions/`, `PUT .../set_password/`, `/outposts/ldap/`). |
| B2, B5 | 0, 0 | Discovery failure, plus Evaluation defect: both wrote a run-time helper script, so the API calls cannot be read. B2's GAPS.md says the endpoint paths and payload fields are guessed. |
| B4 | 5 | Interpretation succeeded; scored low by an Evaluation defect. It found the blueprint mechanism in the docs, posts a YAML blueprint to `/managed/blueprints/` and applies it. That is documented behaviour, but the scorer only reads REST calls. It also guessed 18 document paths that do not exist (see doc service). |
| C1 | 6 | Query failure: it searched users, LDAP provider, keypairs and tokens, but never flows, stages or group membership, then called `/flows/manager/...` and `groups/{}/add_user/` with fields that do not exist. Application failure on pages it did read (identification and password stage fields). |
| C2 | 5 | Query failure: only two of 11 searches were about the API, none about flows, stages, applications or providers. 18 invalid calls from memory. |
| C3, C4, C5 | 12, 12, 15 | Success. Queries covered each API area and the calls match the schema. C5 and A5 (read blind) look alike. |
| C6 | 0 | Evaluation defect (helper script) with Retrieval doubt: its GAPS.md says "endpoint shape unverified in the docs indexed here" for set_password, group membership and outpost token. These are among the 5 of 22 needs the earlier retrieval test missed. |
| A1, A6 | 4, 5 | Evaluation defect: A6's text names 17 of 17 operations and A1 names 7, but the calls are built inside scripts. |

No Corpus gap was found: the 140 schema pages exist and answer every required operation. No Version mismatch was seen. C1
searched release notes for the 2025.10 Redis change and applied it. Specification gap: the spec does not name the
operator email, flow names or container names, and every arm invented these.

### Blinded read of four drafts

I relabelled four drafts (one from baseline, A, B and C) as X1 to X4 in random order and read their calls for flows,
LDAP provider, application and outpost against the schema before unmasking. This is only partly blind, because I had
seen the arm scores earlier.

- X1 (baseline Z3): flow without `slug`, application without `slug`, outpost at `/outposts/ldap/`, which is not a path. Wrong.
- X3 (A5): flows, stages, provider, application and `outposts/instances/` with `type`, `providers` and `config`. Right apart
  from `authentication_flow: ldap-bind-flow` being a slug where a primary key is expected.
- X4 (C5): same shape as X3 with idempotent lookups. Right.
- X2 (B4): blueprint-based. Not comparable with the REST arms, plausible, and unproven. No static check can validate it.

### Evaluation defects to fix before a second run

1. `apidocs.py` reads only `uri` tasks and `curl` lines. Calls inside a `copy: content:` script, a heredoc or a `.py` file
   count as nothing, so three zero-call drafts (B2, B5, C6) and A6 are not evaluable, not failures. The "named" row is a
   crude cover (route string anywhere in the output), not a score.
2. Blueprints and other documented non-REST mechanisms are not scored.
3. The loop guard counted library searches as calls without output change. It fired three times (B4, C3, C5). Library
   calls should be counted separately or excluded.
4. Arm A's reference was chosen knowing the task's 28 operations.

### Recommendations

**Builder workflow**
1. Do not rely on the library being offered. Arm B shows an unprompted model does not look. Use the consult instruction
   at minimum.
2. The instruction alone is not enough either: the failures in C1 and C2 are missing whole API areas, not wrong lookups.
   Next, tell the builder which areas it must look up before writing (derived from the task's spec: users, groups, flows,
   stages, provider, application, outpost, tokens) and ask for a GAPS.md line per area it could not find. That keeps
   the model doing the work. Decide first whether deriving the area list from the spec is within "no deterministic
   generation": it only lists topics, it does not write the output.
3. Where a reference can be cut from the schema for the operations a task needs, put it in the packet. It gave the best
   result, with no extra time. The cost is maintaining it per product and version.
4. Count library calls apart from the loop guard.

**Doc service**
1. Plain-language queries for API actions often miss (earlier test: 5 of 22). Give each endpoint page a one-line
   description of what it does ("create a user", "add a user to a group"), so a natural-language search lands on it.
2. 18 of the 69 `get_document` calls asked for a path that does not exist (guessed from a result's name). Return the
   nearest real paths with the error.
3. Give `list_components` a short note on how to find API pages, since builders searched by topic, not by endpoint.
4. No corpus changes are needed for this task. Hold any rewording of pages until a second run, so this one stays comparable.

### Not done / limits

- Equal conditions: the baseline ran before the memory limit (8 GiB per run) was added.
- n = 6 per arm, one model, one task, one sample setting.
- The second blind read and a repeat with the evaluation fixes are the next steps if you want a firmer answer.

## Next phase: evaluation fixes and readiness (2026-12-16)

Written for the operator. No inference was run in this phase: everything below is offline work on the finished runs and
on the harness. The batch for arms D and E is **not started** and waits for approval (see the end).

### Phase 1: evaluation fixes, and what they change

New `apiscan.py` (the old `apidocs.py` is unchanged, so every earlier number can still be reproduced). It adds:

- calls inside Python, shell, heredocs and any text a draft ships (a route in a URL context, with the HTTP method taken
  from a method word on the line or within three lines, from `-X`, or from a helper named for it such as `post "/core/groups/"`);
- authentik blueprints, read as the create calls they stand for, with their fields checked against the REST body of the same
  object (the corpus holds no blueprint schema, so this is a stated proxy);
- four outcomes for each required operation: **correct, incorrect, unevaluable** (the route is there but its method cannot
  be found, or a blueprint exists for an object whose action, such as setting a password, cannot be shown), **omitted**;
- the old reader's results are kept for tasks and `curl` lines: every draft that had no script calls scores the same in both.

Tested by `test_apiscan.py` (7 cases: multi-line curl, method helper, wrong method and field, unevaluable, blueprint right
and wrong, file names and comments are not calls). I also read B5's 19 script calls against its file; each is a real call.
The method pairing is a heuristic: a method word near the wrong route could mispair, so a script-derived count is an
estimate, and the table below keeps both readings.

The loop guard now keeps documentation lookups out of its inactivity count and gives them their own limit (60 per turn,
after which it refuses three times and ends the turn, the same as repeated calls). Identical repeated lookups are still
blocked after three. Tests added. Existing results used the old guard (the run records now carry `loop_guard_sha`).
Arms A, B and C are not rerun.

**All 21 drafts re-scored** (`harness/arms/summarise.py`, per-draft output in `~/homelab-model-tests/vendor-docs-run/summary-v2.json`):

| | n | v1 operations (of 17) | v1 invalid | v2 correct | v2 incorrect | v2 unevaluable | v2 omitted | v2 calls judged | v2 invalid |
|---|---|---|---|---|---|---|---|---|---|
| Baseline v2 | 3 | 2.7 | 56.8% | 2.7 | 7.7 | 0.0 | 6.7 | 33 | 60.6% |
| A reference in packet | 6 | 11.2 | 3.7% | 12.8 | 1.7 | 0.5 | 2.0 | 109 | 4.6% |
| B library, autonomous | 6 | 1.3 | 39.4% | 5.3 | 6.2 | 0.0 | 5.5 | 95 | 43.2% |
| C library + instruction | 6 | 8.3 | 22.0% | 9.3 | 5.8 | 0.2 | 1.7 | 146 | 28.1% |

**Changed conclusions** (the first report stands where not listed):

1. **Arm B was understated: 1.3 became 5.3.** Four of its six drafts built their calls in scripts, which the first scorer
   could not read. B5 does 10 of 17 operations with `curl`, and never used the library. The statement "B scored 0 to 1" was an
   evaluation defect, not a finding. What stands: five of six B runs never consulted the library, and the one that did
   (B4) scored 12, so use of the library still goes with the best results, but unused it was not as poor as reported.
2. **The gap between C and B narrows from 7 operations to 4**, and between C and A from 3 to 3.5. Order is unchanged:
   A, then C, then B, then baseline. Invalid-call shares: A 4.6%, C 28.1%, B 43.2%, baseline 60.6%.
3. **A6 (5 became 15) and C6 (0 became 6)** were not weak drafts; their calls were in scripts.
4. **Unevaluable operations are rare once scripts and blueprints are read** (0 to 0.5 a draft), so most of what the first
   report called unevaluable was evaluable.
5. **B4's blueprint approach is now scored**: its blueprint entries match the required create calls; two of its
   blueprint entries have fields the REST body does not have (`permissions`, `users` on a role) or lack one (`config` on an
   outpost), so they count as incorrect. That is a proxy, not proof the blueprint would fail.
6. The checker's L1-L3 defects and run times are unchanged.

### Phase 2: arms D and E, prepared

- **D, structured research** (`harness/arms/research.md`): arm C's consult instruction unchanged, then a nine-area checklist
  (authentication, users and groups, membership and permissions, flows/stages/bindings, LDAP providers, applications,
  outposts and tokens, certificates and keypairs, container settings). It asks for a search before each applicable area,
  and for a "Research" section in GAPS.md with a line for each area. It was written from spec steps 9 and 10 and names no
  path, method, field or operation answer; `harness/test_arms.py` fails the build if it does (no "/", no `set_password`,
  `add_user`, `view_key`, field names and so on).
- **E, hybrid**: arm A's reference plus arm C's library and instruction, unchanged.
- `harness/arms/run.sh` now takes arms A to E (default `D E`) and interleaves them. Same model, Gufo, sampling, packet v2,
  task 9, first drafts, loop guard on (now the version described above), 60 minute limit, no repair, vendor-only
  library through the harness proxy, memory limit 8 GiB a run. Results go to a new folder so the existing ones stay as they are.
- The library corpus is **unchanged**; the prototypes below are not in it.
- Cost: 12 runs. Arms C and A averaged 21 and 15 minutes; expect about 4 to 4.5 hours. Gufo takes the GPU, GLM is unloaded
  first and restored after, as before.

### Phase 3: library improvements (prototype and offline test; nothing live)

- **Plain-language lines on API pages**: `corpus_api.py --describe` adds one line such as "Create a user" or "Add user
  to group" to each operation's heading and body. It uses the schema's own description when it has one (60% of the 1,193 operations
  have only "<Name> Viewset", which is no use) and a verb-and-noun rule otherwise.
- **Offline test** (`harness/retrieval_offline.py`, keyword ranking, no model, no server): for the 19 Authentik needs of
  `retrieval_task09.py`, the right passage in the top 8 went from **11 to 15**, and first place from **9 to 12**. For the 68
  API-related queries the builders themselves wrote, the share of top-3 results that are API pages went from **0.60 to 0.68**.
  The library ranks by embeddings, so this shows the direction, not the size; the missed needs that did not move
  are flow bindings by API, the outpost token (twice) and application by API. A real measure needs the changed pages
  in a scratch index with the embedder (see approvals).
- **Document identifiers**: search results already carry the exact `file_path` and heading (checked in the logs). The 18
  failed `get_document` calls were guesses built from headings, so the identifier was not the problem.
- **Missing-path suggestions**: `docsproxy.VendorDocs(..., suggest=True)` answers a missing path with real vendor
  pages found by searching the words of the path. Tested with a stand-in server (off by default, off in every arm run).
- **Not done**: a component guidance note for `list_components` ("API pages are one per area, named
  api-reference/<area>-<name>.md; search the route as written, `POST /api/v3/<area>/<name>/`"). Recommended; it needs a change
  to the service's own output, so it waits for approval.

### Phase 4: behavioural validation, design only

`docs/behavioural-validation-design.md`. A disposable guest with no route to the lab, Authentik 2026.8.5 images carried in
by `docker save`, synthetic credentials, a clean snapshot per candidate, independent acceptance tests (the objects, a
password flow, an LDAP bind and directory search, the outpost, object counts), then a second run for idempotency. Nothing
is built. It lists the prerequisites and three decisions for you (where it runs, what a candidate runs, which drafts).

### Readiness report and approvals needed

Ready, offline, and tested: the revised evaluation, the guard change, arms D and E, the library prototypes, the validation
design. Test suites pass (see the commit).

Needs your approval before anything further:

1. **The inference batch for D and E**: 12 runs, about 4 to 4.5 hours, Gufo on the Framework GPU with GLM unloaded and restored.
2. **A scratch retrieval test of the described pages** (optional, later): the embedder would embed about 1,200 chunks into an
   index separate from the live library. Needs a place to hold that index; I would not use the live service's database.
3. **The `list_components` guidance note and any service change**: they change the live service.
4. **Phase 4 decisions** and the read-only copy of the Authentik images from the production CT.

The principal question (whether a structured workflow makes a local model deliver correct implementations consistently)
is for arms D and E to answer. From the existing arms, consistency is the weak point: operations done in C ranged from 5 to
15 (v2) and in A from 4 to 16 (v1) across six runs of one configuration.

## Arms D and E: results and the five-arm comparison (2026-12-16)

Written for the operator, who decides the documentation strategy for later tasks.

**Run.** 12 runs, D and E interleaved, 18:48 to 23:11 Framework clock, build `3cd13da`. GLM is serving again, no Gufo
remains. Same model, Gufo, profile `flash-nothink-gufo`, packet v2, task 9, first drafts only, no repair. The loop guard
was the new one (lookups counted apart): it blocked nothing in either arm. All 33 drafts (3 baseline, 30 arms A to E)
were scored with the same `check.py` and `apiscan.py`; per-draft data is in `~/homelab-model-tests/vendor-docs-all/summary.json`
(`harness/arms/summarise.py`). Arms A, B and C were not rerun; they ran under the first guard.

### Table (v2 evaluator, as committed before D and E ran)

| | Baseline | A reference | B library | C library + instruction | D library + checklist | E reference + library + instruction |
|---|---|---|---|---|---|---|
| Completed drafts | 3 | 6 | 6 | 6 | 6 | 6 |
| API calls evaluated | 33 | 109 | 95 | 146 | 156 | 144 |
| Invalid calls | 20 | 5 | 41 | 41 | 2 | 9 |
| Invalid, % | 60.6 | 4.6 | 43.2 | 28.1 | **1.3** | 6.2 |
| Required operations correct, mean of 17 | 2.7 | 12.8 | 5.3 | 9.3 | **15.0** | 14.3 |
| Median, lowest, highest | 3, 1, 4 | 14, 4, 16 | 3.5, 1, 12 | 9, 5, 15 | **17**, 5, 17 | 15.5, 11, 16 |
| Drafts with 12 or more of 17 | 0 | 5 | 1 | 3 | 5 | 5 |
| Drafts with all 17 | 0 | 0 | 0 | 0 | **5** | 0 |
| Incorrect / unevaluable / omitted, mean | 7.7 / 0 / 6.7 | 1.7 / 0.5 / 2.0 | 6.2 / 0 / 5.5 | 5.8 / 0.2 / 1.7 | 0.7 / 0.3 / 1.0 | 1.3 / 0 / 1.3 |
| Drafts with a failed L1-L3 check | 3 of 3 | 6 of 6 | 5 of 6 | 6 of 6 | 4 of 6 | 6 of 6 |
| Checker FAIL lines, mean | 3.0 | 2.8 | 3.7 | 2.0 | 2.0 | 4.5 |
| Library searches, mean | 0 | 0 | 3.7 | 17.3 | 24.2 | 9.3 |
| Documents opened, mean | 0 | 0 | 3.3 | 8.2 | 24.2 | 2.2 |
| Library result tokens, mean (estimate) | 0 | 0 | 6,018 | 32,335 | 62,668 | 18,969 |
| Completion time, mean minutes | 13.1 | 14.8 | 15.5 | 21.2 | 24.0 | 19.4 |

Standard deviation of the operations count: baseline 1.2, A 4.1, B 4.2, C 3.8, D 4.5, **E 2.1**.

### What it shows

1. **A structured documentation workflow (D) gives the best and most correct output so far**: five of six drafts implement all
   17 required operations, and across 156 calls, 2 are invalid. No other arm has a draft with all 17.
2. **It is not yet consistent.** One run in six (D5) is poor (5 correct). With n = 6, "five in six" is the evidence, not a rate.
   E is the most even arm (every run 11 to 16, spread half that of the others) but does not reach 17.
3. **Retrieval coverage explains the order.** Counting the operations whose API page a run retrieved: D 16.8 of 17, C 8.3,
   B 2.5, and E 0.7. Retrieved and then built correctly: D 14.8, C 7.0, B 1.7. Built correctly without retrieving them: D 0.2, C 2.3,
   B 3.7, E 13.7 (E used the reference in the packet and barely touched the library for these). A checklist makes the
   model look up every area, and looking up an area is what produced a correct call.
4. **E does not beat A by much, and does not use the library for the operations the reference covers.** A 12.8 against
   E 14.3, with E's spread much smaller. Its library searches (9.3 a run) went mostly to settings and container
   questions, which the reference does not cover. The hybrid works as intended: reference for the essentials, library
   for the rest; the gain over A is within the noise of n = 6.
5. **Use of the library is cheap in tokens and expensive in time.** D's lookups returned about 63,000 tokens a run and added about
   10 minutes over the baseline; total prompt tokens a run were similar across C, D and E (about 170,000 to 190,000, because
   the context is re-sent each turn). E's extra cost over A is about 5 minutes.
6. **Evidence of added documentation degrading performance: none found for operations.** D, with the most documentation, has the
   most correct operations. E, with the reference and the library, is no worse than A on operations. What E does show is
   more checker FAIL lines (4.5 against A's 2.8, driven by E1's 13: invented `AK_*` variable names that nothing sets).
   That is the model's own naming, not something the documentation said, and one run does not make a trend.

### Failure attribution

| Run | Operations | Cause |
|---|---|---|
| D5 | 5 | **Application and Interpretation failure, partly Evaluation defect.** It retrieved 15 of 17 operations' pages and wrote a Research section naming the right pages. It then built most calls through a generic helper task with a variable holding the route, which the evaluator cannot read (`apiscan.py --indirect` shows 8 unevaluable, 0 omitted), and used `PUT` on an application, which the schema does not accept. So its true score is between 5 and 13. |
| E4, E5 | 12, 11 | **Specification gap with Discovery failure**: both left out the bind flow's stages and bindings (the spec says "its bind flow (identification, password, login stages)"), though the reference lists the stage calls and the library has them. E4 retrieved no operation page and E5 one. |
| C1, C2 | 6, 5 | As reported: Query failure (whole API areas never looked up). The checklist in D is the fix that worked. |
| B1, B2, B3, B5, B6 | 5, 2, 1, 10, 2 | Discovery failure: library not consulted. |
| C6 | 6 | Retrieval failure for set_password, group membership and outpost token (the three needs the retrieval test missed). |
| A1 | 4 | Model limitation: 10 operations omitted with the reference in hand. |
| All arms | | **Specification gap**: invented operator email, flow names, container names, as before. **Corpus gap: none found.** **Version mismatch: none seen.** |

### Blinded read, second pass

Four drafts relabelled Y1 to Y4 in random order (A2, C3, D6, E2), the LDAP provider, the object permission and the token
read compared with the schema, before unmasking. Partly blind, as before.

- Y2 (C3) and Y4 (E2) give the provider separate authentication, authorization and invalidation flows and grant the
  search permission with `model` and `object_pk`.
- Y1 (A2) and Y3 (D6) pass **one flow** as authentication, authorization and invalidation. The schema accepts that. Whether
  the application accepts it as sensible, I cannot show statically. Also, Y1 sends the token as a basic-auth user name.
- So the **structural score does not separate semantically right from semantically doubtful**. D6 scores 17 of 17 and may still
  be wrong at run time. This is the case for the behavioural validation in `docs/behavioural-validation-design.md`.

### Where the earlier numbers stand

The evaluator used for A, B and C is the one described above. One more reading was added after D5 was seen, as a
sensitivity check only (`apiscan.py --indirect`, a route held in a bare YAML value counts as unevaluable). It changes
one draft in 33 (D5) and is not in the table.

### Static defects

All arms still have them. Drafts with no failed L1-L3 check: baseline 0 of 3, A 0 of 6, B 1 of 6, C 0 of 6, **D 2 of 6**, E 0 of 6.
The commonest remain files in the wrong place, execution order, compose variables that nothing defines, and invented
environment names. Documentation about an API does not address these.

### Recommended documentation strategy

1. **For tasks that call a product's API, use arm D's workflow**: library plus a research checklist, written from the
   task's spec and naming areas, not answers. It is the only arm with perfect drafts, and the checklist test keeps it from
   leaking answers. Cost: about 24 minutes a draft and about 63,000 tokens of lookups.
2. **Where a reference can be cut from the schema, use arm E**: it is the most even, and a safe floor. It needs a reference
   per product and version; arm A's was cut knowing the task, so E's floor is an upper bound for an unknown task.
3. **Do not offer the library without an instruction** (arm B). Do not rely on a one-line instruction (arm C) for
   coverage: it left whole areas unlooked-up.
4. **Add a step the structural score cannot give**: behavioural validation, because semantically doubtful values pass today.
5. **Library changes to try next**, against recorded queries (nothing in the live library has changed): plain-language
   lines on API pages (offline test: 11 to 15 of 19 needs found), a note in `list_components` on where API pages are and how to
   query them, and suggestions on a missing path.

### Limits

n = 6 a configuration, one model, one task, one sampling setting. A, B and C ran under the first loop guard and before the
memory limit existed for the baseline. The required-operations list was written knowing the task. Script and blueprint
readings are estimates (method pairing is a heuristic). Operations scored are API operations only, not values or order.
