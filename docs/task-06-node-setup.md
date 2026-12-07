# Task 6: set up the new server

Produce what is needed to take a freshly installed Proxmox to the point where task 1 can be deployed. A mock-up for review (`phase/2`).

Inputs: [spec/node.pl](../spec/node.pl), [spec/bootstrap.pl](../spec/bootstrap.pl), [conventions.md](conventions.md), [parallel-lab.md](parallel-lab.md).

## Produce

In `output/task-06/`:
- every `node_file/2`
- every `node_edit/2` and `carried_fix/2`, as snippets under `additions/`
- the check required by `env_rule/1`
- a runbook for the `node_step/3` list, in order, with the exact command for each `script` step
- `GAPS.md` (see [process.md](process.md)), including every `open/1` item

## Out of scope

- Applying anything, or running anything against a real system, the router included.

## Done when

The output satisfies [acceptance.md](acceptance.md) and every `env_rule/1` and `node_rule/1`.
