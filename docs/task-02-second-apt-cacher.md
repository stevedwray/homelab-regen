# Task 2: a second apt-cacher

Produce the files for **one extra package cache guest**, built next to an existing one, on a second Proxmox node that shares the same VLANs. A mock-up for review (`phase/2`).

Inputs: [spec/stacks/apt_cacher.pl](../spec/stacks/apt_cacher.pl) (what it is and must do), [spec/environment/apt_cacher.pl](../spec/environment/apt_cacher.pl) (the values for `apt_cacher`), [conventions.md](conventions.md) (file formats), [parallel-lab.md](parallel-lab.md) (what must not be inherited).

## Produce

In `output/task-02/`, laid out as in conventions:
- `stack.yaml`, `STACK_CONTRACT.md`, `smoke-test.sh`, the node's `terragrunt.hcl`
- the deploy playbook, with every behaviour item in the stack spec
- the flow record file and the `guests.yaml` entry
- the `.env.<node>` additions
- the additions to existing files listed in `wiring/3` (Terraform variable and template map, secret manifest), as snippets under `output/task-02/additions/`, with their cautions
- `GAPS.md` (see [process.md](process.md))

## Out of scope

- Applying anything, or running anything against a real system.
- Switching any client to the new cache.
- Any change to the existing cache, DNS, or other guests (the `wiring/3` additions are additive and are in scope).
- Writing the carried roles.

## Done when

The output satisfies [acceptance.md](acceptance.md) and `GAPS.md` lists every guess.
