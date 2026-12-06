# homelab-spec

A specification and documentation of the critical infrastructure of a Proxmox homelab, written so that someone who has **not seen the lab's repository** can produce the infrastructure code for it.

There is no infrastructure code in here, on purpose. The point is to find out whether the spec and the docs are enough.

## How to use this

1. Read [docs/process.md](docs/process.md): who does what, and what you may and may not look at.
2. Read [docs/overview.md](docs/overview.md), [docs/conventions.md](docs/conventions.md) and [docs/parallel-lab.md](docs/parallel-lab.md).
3. Do the task in [docs/task-01-second-step-ca.md](docs/task-01-second-step-ca.md), using [spec/stacks/step-ca.yaml](spec/stacks/step-ca.yaml) and [spec/inputs.yaml](spec/inputs.yaml).
4. Write your output in a **separate working directory**, not in this repo, and write down every place the spec did not tell you something (see the task).

## Contents

| Path | What |
|---|---|
| `docs/process.md` | The test: roles, rules, what to hand back |
| `docs/overview.md` | The nine core services, what each does, build order |
| `docs/bootstrap.md` | Why the order is what it is, the cycle and how it is broken |
| `docs/parallel-lab.md` | What a new environment must supply or generate, and must never inherit |
| `docs/conventions.md` | The target repository's layout and file formats |
| `docs/acceptance.md` | How the output is judged |
| `docs/task-01-second-step-ca.md` | The first task |
| `spec/core.yaml` | The core set, kinds, needs, fallbacks, environment inputs |
| `spec/stacks/step-ca.yaml` | The certificate authority, as a parameterised model |
| `spec/inputs.yaml` | The values for the new guest |
