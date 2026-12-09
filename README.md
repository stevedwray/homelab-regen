# homelab-spec

A specification and documentation of the critical infrastructure of a Proxmox homelab, written so that someone who has **not seen the lab's repository** can produce the infrastructure code for it.

There is no infrastructure code in here, on purpose. The point is to find out whether the spec and the docs are enough.

## How to use this

The spec is Prolog (needs `swipl`). Ask it rather than guessing:

```bash
./ask.sh 'build_order(L)'                 # what is built when
./ask.sh 'before(openbao, P)'             # what must be up first
./ask.sh 'blocked_without(step_ca, C)'    # who cannot be (re)built while it is down
./ask.sh 'step(step_ca, N, What)'         # what the deploy must do, in order
./ask.sh 'value(step_ca, K, V)'           # the values for the guest being built
python3 packet.py 12 --workspace ~/builder/task-12     # one folder, one builder run: task, rules and facts in PACKET.md
python3 check.py ~/builder/task-12/output/task-12 12 --target <target repository>
python3 check_roles.py <target-repo>      # reviewer only: role descriptions against the real role code
```

## Contents

| Path | What |
|---|---|
| `spec/design.pl` | Requirements, and the decisions that meet them (Terragrunt per guest, orchestration, Terraform/Ansible split) |
| `spec/roles.pl` | What the shared roles do, read and contact on your behalf, and their switches |
| `spec/wiring.pl` | What a new guest must be added to in existing files |
| `spec/services.pl` | The nine core services, what each needs, the two bootstrap exceptions, environment items |
| `spec/stacks/<service>.pl` | One guest's design: properties and the ordered deploy steps (`step_ca`, `openbao`, `apt_cacher`, `technitium`) |
| `spec/environment/<service>.pl` | This lab's values for that guest: address, id, flows, secret variable names |
| `spec/bootstrap.pl` | The first secrets of a new server and how the store is filled |
| `spec/node.pl` | Setting up the new server before any guest |
| `spec/secrets.pl` | Keeping secrets off GitHub |
| `spec/rules.pl` | The questions the spec can answer |
| `docs/` | Process, overview, conventions, parallel-lab rules, acceptance, task 1 |
| [`docs/model-testing.md`](docs/model-testing.md) | Plan for testing local models and tools against this spec (not for builders) |
| `ask.sh`, `packet.py`, `check.py` | Query; write a builder packet; check its output |
| [`harness/`](harness/README.md) | Runs tools and models against tasks in a sandbox (not for builders) |
| `test_spec.py`, `test_tools.py` | Tests (`python3 -m unittest test_spec test_tools`) |
