# How the output is judged

By the reviewer, against this spec, the lab's real repository and the live environment. None of it is applied.

The current phase is a mock-up (`phase/2`): the output is judged as code for review and as a test of the spec, not for readiness to deploy.

## Before a task is handed out

`python3 check_roles.py <target-repo>` reports role descriptions that disagree with the code, or whose role changed since it was last read. Re-read, fix `spec/roles.pl`, then record the new id in `spec/roles_reviewed.pl`.

## Mechanical checks

`check.py` covers the parts of these that can be read from files and prints what it did not check. A pass is not a review: a name being present says nothing about whether it is used correctly.

0. **Wiring:** every `wiring/3` item is delivered as an addition, and its cautions are stated.
1. **Files:** every file in [conventions.md](conventions.md) for the guest exists, with the fields it requires, and no extra tracked files.
2. **Spec facts:** hostname, zone, sizing, `depends_on` and `provides` match the Prolog spec (`check.py` covers these).
3. **No production identity:** the output names none of production's addresses, hostnames, vmid, domain, root certificate, or secrets (except what `accepted/3` allows), and no environment value falls back to a production default.
4. **No collision:** the new address, hostname and vmid are not in use by a production guest (checked against the lab's own facts).
5. **Parses:** YAML parses; `ansible-playbook --syntax-check` passes on the playbook; the stack loads under the lab's own checker without new violations.
6. **Behaviour:** each behaviour item in the stack spec is present in the playbook (see the task).
7. **Secrets:** none in any file; every secret is read from the environment and fails closed when missing.
8. **Network:** every `allowed_in`, `allowed_out` and `router_rule` for the guest is delivered and nothing more; each record has a unique id and a reason; the guest starts blocking.

## Judgement

- Is every guess in `GAPS.md` real? Are there gaps the builder did not notice?
- Does anything depend on knowledge only available in the lab's repository?
- Would applying it, in the order the docs say, succeed? (Read, not run.)
- What would the reviewer have to change to make it correct, and was that change something the spec could have said?

The reviewer reports findings per item and, for each failure, whether the fix belongs in the spec, the docs or the output.
