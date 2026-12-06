# Task 1: a second step-ca

Produce the files for **one extra certificate authority guest**, built next to an existing one, on a second Proxmox node that shares the same VLANs.

Inputs: [spec/stacks/step-ca.yaml](../spec/stacks/step-ca.yaml) (what it is and must do), [spec/inputs.yaml](../spec/inputs.yaml) (the values), [conventions.md](conventions.md) (file formats), [parallel-lab.md](parallel-lab.md) (what must not be inherited).

## Produce

In a separate output directory, laid out as in conventions:
- `stack.yaml`, `STACK_CONTRACT.md`, `smoke-test.sh`, the node's `terragrunt.hcl`
- the deploy playbook, with every behaviour item in the stack spec
- the flow record file and the `guests.yaml` entry
- the `.env.<node>` additions
- `GAPS.md` (see [process.md](process.md))

## Out of scope

- Applying anything, or running anything against a real system.
- Switching any client to the new CA, or distributing its root certificate.
- Any change to the existing CA, DNS, or other guests.
- Writing the carried roles.

## Done when

The output satisfies [acceptance.md](acceptance.md) and `GAPS.md` lists every guess.
