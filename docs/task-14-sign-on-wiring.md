# Task 14: sign-on wiring (second pass)

Produce the changes that give the new lab's secrets store and registry a single sign-on login. A mock-up for review (`phase/2`).

Inputs: [spec/signon.pl](../spec/signon.pl), [spec/network.pl](../spec/network.pl), [spec/roles.pl](../spec/roles.pl), [spec/stacks/authentik.pl](../spec/stacks/authentik.pl), [spec/stacks/openbao.pl](../spec/stacks/openbao.pl), [spec/stacks/harbor.pl](../spec/stacks/harbor.pl) and their files in `spec/environment/`, [conventions.md](conventions.md). Query them with `./ask.sh '<goal>'`.

## Produce

In `output/task-14/`:
- the playbook tasks and scripts for every `signon_step/3` that is not the operator's
- the secret manifest additions and the connection records
- a runbook with the operator's steps, in order, and how to undo each part
- `GAPS.md` (see [process.md](process.md))

## Out of scope

- Applying anything, or running anything against a real system.
- A sign-on check on the reverse proxy.

## Done when

Every `signon_step/3` is implemented or in the runbook, every `signon_rule/1` holds, and the output satisfies [acceptance.md](acceptance.md).
