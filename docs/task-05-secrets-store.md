# Task 5: the secrets store and its bootstrap

Produce the files for the new server's secrets store and the scripts that fill it. A mock-up for review (`phase/2`).

Inputs: [spec/stacks/openbao.pl](../spec/stacks/openbao.pl), [spec/environment/openbao.pl](../spec/environment/openbao.pl), [spec/bootstrap.pl](../spec/bootstrap.pl), [spec/roles.pl](../spec/roles.pl), [conventions.md](conventions.md).

## Produce

In `output/task-05/`:
- `stack.yaml`, `STACK_CONTRACT.md`, `smoke-test.sh`, the deploy playbook and the flow record
- the generator and configuration scripts for `bootstrap/3` steps marked `script`
- the policies
- a runbook for the steps marked `operator`, in order
- `GAPS.md` (see [process.md](process.md)), including every `open/1` item

The spec gives the literal configuration (`file_content/3`), policies (`policy/3`), identities (`auth_role/4`) and manifest contents (`store_entry/3`). Query them; do not leave a script as a stub where the spec has the fact.

## Out of scope

- Applying anything, or running anything against a real system.
- Generating real secret values. Tests use made-up ones.
- Single sign-on.

## Done when

The output satisfies [acceptance.md](acceptance.md) and every `kit_rule/1` and `store_rule/1`.
