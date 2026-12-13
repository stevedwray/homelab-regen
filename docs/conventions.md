# Conventions of the target repository

The builder's output must fit a repository with these conventions. Paths are relative to the output directory.

## Files for one guest (a "stack")

| File | Purpose |
|---|---|
| `terraform/lxc/stacks/<stack>/stack.yaml` | The guest: identity, sizing, network, dependencies, what it provides |
| `terraform/lxc/stacks/<stack>/STACK_CONTRACT.md` | Prose contract: purpose, network, inputs, provides, dependencies, persistent state, what must not be edited casually |
| `terraform/lxc/stacks/<stack>/smoke-test.sh` | A health check that exits non-zero on failure and requires a *success* result (not just a connection) |
| `terraform/lxc/environments/<node>/<stack>/terragrunt.hcl` | Binds the stack to a Proxmox node (content below) |
| `terraform/lxc/ansible/playbooks/<playbook>.yml` | The deploy playbook named by `ansible_playbook` |
| `terraform/lxc/flows/to/<hostname>.yaml` | Permitted flows into the guest |
| `terraform/lxc/flows/guests.yaml` | One entry per guest that has a firewall file (name, node, vmid, zone, blocking) |
| `.env.<node>` additions | Non-secret variable names and values for the new guest (below) |

Generated files (`inventory.yml`, `inventory.generated.yml`, `generated/*.fw`) are not written by hand. After adding a flow record or guest, the target repository regenerates `generated/*.fw` with `python3 scripts/firewall_sim_rules.py --write`; that is an integration step, not part of the builder's output.

## stack.yaml fields

```yaml
hostname: <name>                 # the guest's name; unique in the lab
ip_address: "${lab_ip_<x>}/24"   # always an environment variable reference, never a literal address
gateway: "${lab_gw_<zone>}"
dns_server: "${lab_gw_<zone>}"   # guests resolve through the zone gateway, which does not need the existing lab
vmid: <integer>                  # unique per node
cores: <int>
memory: <MiB>
swap: <MiB>
rootfs_size: <GiB>
storage_profile: platform-default
template_name: <container template file>
tags: [<free text>]
depends_on: [<stack names>]      # stacks that must exist first
provides:                        # what others may connect to
  - {service: <id>, port: <n>, protocol: tcp|udp}
network:
  zone: <zone name>              # for example mgmt_seg
ansible_playbook: "<playbook name without .yml>"
deployment_tier: platform|apps
portainer_agent: false
apt_cacher_host: "${<package_cache_variable>}"   # only when value(S, package_cache_variable, V) is set, or property(S, apt_cacher_host, '')
```

Variable references use the lower-case form `${lab_ip_<x>}`; the same value appears in the node's env file as `LAB_IP_<X>` (read by playbooks) and `TF_VAR_lab_ip_<x>` (read by Terraform).

## terragrunt.hcl for a node binding

```hcl
include "root" {
  path = find_in_parent_folders()
}

terraform {
  source = "${get_repo_root()}/terraform/lxc//"
}

inputs = {
  stack_name      = basename(get_terragrunt_dir())
  stack_yaml_path = "${get_repo_root()}/terraform/lxc/stacks/${basename(get_terragrunt_dir())}/stack.yaml"
  generated_dir   = get_terragrunt_dir()
}
```

## Deploy playbook shape

- `hosts: all`, `become: true`, `gather_facts: false`, a `pre_tasks` that waits for the guest to accept a connection and then gathers facts.
- `roles:` lists carried roles by name (interfaces below). Do not write them.
- Secrets are read from environment variables with `lookup('env', ...) | mandatory(...)` so a missing value fails the play. They are never written into the repository.
- In check mode (`--check`) tasks that need a live host guard with `when: not ansible_check_mode` or `ignore_errors: "{{ ansible_check_mode }}"`.
- A task that must not log a value sets `no_log: true`.

## Carried roles (exist in the target repository; reference by name)

What each does, what it reads, what it contacts and how to switch parts off is in [spec/roles.pl](../spec/roles.pl). Which roles a service uses, and its switch settings, are `uses_role/2` and `setting/3`; put the settings in the playbook's `vars`.

## Flow records (`flows/to/<hostname>.yaml`)

```yaml
destination: <hostname>
flows:
- id: fw-<from>--<to>--<protocol>-<port>     # unique
  from: <a stack hostname or a nodes.yaml name>
  service: <a `provides` service id of the destination>   # or protocol + port
  why: <reason>
  status: proposed            # what flow_status/4 says; approved needs the operator's approval in evidence
  trigger: runtime            # runtime | deploy-time | scheduled | on-demand
  evidence:
  - <where this came from>
```

### Adding a record to another guest's file

A record belongs in the file of the guest the connection goes **to**. When the new guest is the one that connects, the
record does not go in the new guest's file: deliver it for the other guest, as `flows/to/<other hostname>.yaml`, holding
only the new records, in the same shape:

```yaml
destination: <other hostname>
flows:
- id: fw-<this hostname>--<other hostname>--<protocol>-<port>
  from: <this hostname>
  service: <a `provides` service id of the other guest>
  why: <reason>
  status: proposed
  trigger: runtime
  evidence:
  - <where this came from>
```

In `flow_in(D, From, Service, Why)`, `D` is the service that is connected to and `From` is the one that connects.

A property that is missing means *unknown*, never "no". A new guest starts **blocking** (`blocking: true`), in both directions.

The records come from `flow_in/4`, which is derived from [spec/network.pl](../spec/network.pl). Outbound rules (`allowed_out/6`) and router rules (`router_rule/4`) have no file format yet: deliver each as a table in `network-rules.md`.

## guests.yaml entry

```yaml
- name: <hostname>
  node: <node>
  vmid: <vmid>
  zone: <connection-tracking zone number>
  blocking: true
```

## env additions (`.env.<node>`)

```bash
export LAB_IP_<X>='<address>'
export TF_VAR_lab_ip_<x>='<address>'
```

Non-secret values only. Passwords, tokens and keys are never written to any env file.

## Optional stack.yaml blocks

A service that does not run containers (`property(S, docker_enabled, false)`) sets `docker_enabled: false` and declares no Docker volume.

A `data_volume/5` fact becomes, with `profile` = `value(S, data_volume_profile, P)`:

```yaml
extra_mount:
  logical_name: <name>
  path: <path>
  size: "<size>"
  profile: <profile>
  backup_policy: include|exclude
  mutation_policy: grow-only
  resize_control_plane: operational
```

A `docker_volume/3` fact (a service that runs containers) becomes:

```yaml
docker_mount:
  logical_name: docker-data
  path: /var/lib/docker
  size: "<size>"
  backup_policy: include|exclude
  mutation_policy: grow-only
  resize_control_plane: operational
```
