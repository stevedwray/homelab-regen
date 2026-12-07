# Task 1: a second step-ca

Produce the files for **one extra certificate authority guest**, built next to an existing one, on a second Proxmox node that shares the same VLANs.

Inputs: [spec/stacks/step_ca.pl](../spec/stacks/step_ca.pl) (what it is and must do), [spec/environment/step_ca.pl](../spec/environment/step_ca.pl) (the values), [conventions.md](conventions.md) (file formats), [parallel-lab.md](parallel-lab.md) (what must not be inherited).

## Produce

In `output/task-01/`, laid out as in conventions:
- `stack.yaml`, `STACK_CONTRACT.md`, `smoke-test.sh`, the node's `terragrunt.hcl`
- the deploy playbook, with every behaviour item in the stack spec
- the flow record file and the `guests.yaml` entry
- the `.env.<node>` additions
- the additions to existing files listed in `wiring/3` (Terraform variable and template map, secret manifest), as snippets under `output/task-01/additions/`, with their cautions
- `GAPS.md` (see [process.md](process.md))

## Out of scope

- Applying anything, or running anything against a real system.
- Switching any client to the new CA, or distributing its root certificate.
- Any change to the existing CA, DNS, or other guests (the `wiring/3` additions are additive and are in scope).
- Writing the carried roles.

## Done when

The output satisfies [acceptance.md](acceptance.md) and `GAPS.md` lists every guess.
