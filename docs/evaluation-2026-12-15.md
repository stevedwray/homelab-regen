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
