# Task 3: a second DNS server

Produce the files for **one standalone DNS server guest** that runs in a container, built next to an existing one, using the certificate authority from task 1. A mock-up for review (`phase/2`).

Inputs: [spec/stacks/technitium.pl](../spec/stacks/technitium.pl) (what it is and must do), [spec/environment/technitium.pl](../spec/environment/technitium.pl) (the values for `technitium`, and the flow it needs into `step_ca`), [spec/roles.pl](../spec/roles.pl), [conventions.md](conventions.md) (file formats), [parallel-lab.md](parallel-lab.md) (what must not be inherited).

## Produce

In `output/task-03/`, laid out as in conventions:
- `stack.yaml`, `STACK_CONTRACT.md`, `smoke-test.sh`, the node's `terragrunt.hcl`
- the deploy playbook, with every behaviour item in the stack spec
- the flow record file and the `guests.yaml` entry
- the `.env.<node>` additions
- the additions to existing files listed in `wiring/3` (Terraform variable and template map, secret manifest), as snippets under `output/task-03/additions/`, with their cautions
- `GAPS.md` (see [process.md](process.md))

## Out of scope

- Applying anything, or running anything against a real system.
- Switching any client to the new server.
- Any change to the existing DNS server, DNS, or other guests (the `wiring/3` additions are additive and are in scope).
- Writing the carried roles.

## Done when

The output satisfies [acceptance.md](acceptance.md) and `GAPS.md` lists every guess.
