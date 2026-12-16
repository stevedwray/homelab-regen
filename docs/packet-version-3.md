# Packet version 3: the shared defect classes (2026-12-16)

Behavioural validation of six drafts (see `behavioural-validation-results-2026-12-16.md`) found the same repository and tool mistakes
in most of them. Version 3 of the packet states those facts, from the spec and from the real repository, and the checker tests
for them. Version 2 packets are those of the earlier commits (up to `8105088`); they are not reproduced by this code.

## What was changed, per class

| Class (drafts affected) | In the packet | In the checker | Where the fact comes from |
|---|---|---|---|
| Root certificate path wrong (5 of 6) | Table "Where things are in the repository": the certs folder is `{{ playbook_dir }}/../../../../certs`; no certs folder under `terraform/` | `repository and tools`: the depth of `certs` below `playbook_dir` must be 4 | `spec/repository.pl` `repo_dir/3`; the `lxc_base` role reads the same path |
| `docker_compose_v2` parameter that does not exist (4 of 6) | "Parameters of community.docker.docker_compose_v2": the 33 that exist, and how to validate | same check: any other parameter is a finding | `spec/repository.pl` `tool_options/2`, `tool_note/2`, read from the installed collection (5.0.4) with `ansible-doc` |
| Certificate never put where the stack mounts it, or the role never applied (4 of 6) | "What the carried roles leave on the guest": `/etc/lxc-tls/tls.crt`, `tls.key`, owner, group, mode; "mount the directory they are in". Step 7 now says the certificate directory is the role's, nothing needs copying. `lxc_tls_key_group`, `lxc_tls_dir`, `lxc_tls_reload_command` added to the role's inputs | existing check "role is not used" (comments are ignored) | `spec/roles.pl` `role_output/3` and `role_input/4`, from the role's own defaults |
| Bootstrap password and token never given to the server container (3 of 6) | Step 7 says so; `container_setting/3` lists both for the server image | existing `container settings` check now requires both | `spec/stacks/authentik.pl` |
| Variable or environment name invented or read as the wrong kind (4 of 6) | "Environment variables a deploy of this guest may read (the complete list)", 25 names including `PVE_ENV`; "an Ansible variable of the same name does not exist unless the playbook sets it" | existing `reads X, which nothing sets` | `speclib.environment_names()`, the same function the validation environment uses to define them |
| A variable visible only inside one task; `until: true` | two lines under "How a playbook is run and what it can see" | `until: true` is a finding | `spec/repository.pl` `play_note/1` |

## Not in the packet, on purpose

The API shape mistakes (`pk` against `uuid`, status codes, the permission codename form, the `Token` scheme, which flow field the LDAP
outpost binds through) are not in the packet. They are what the documentation workflow (arms D and F) is meant to supply, and putting
them in the packet would change the thing under test. A test keeps them out.

## Verified before stating

- The certificate directory mounted as it is (`/etc/lxc-tls:/certs/lab-ldap:ro` and `:/certs:ro`, files `tls.crt` and `tls.key`) is
  discovered as the keypair `lab-ldap` and serves TLS: the control run passes 12 of 12, applies again with nothing changed.
- The parameter list was read from the installed collection, and `validate` is not in it (two earlier runs failed on it).
- The path depth was checked against the real repository (`lxc_base`).

## Checked against the six validated drafts

The new check flags all five drafts it applies to (D5, D6, A4, C6, E3). The `container settings` check now also fires for D6, A4, C6
and E3 (bootstrap settings missing) and not for D5, which does pass them: matching what the runs showed.

It also found the same mistakes in the hand-written known-good output for task 7 (`harness/baseline/task-07`), which had never been
executed: `certs` two levels up instead of four. Corrected.

## Consequences for comparisons

- Packet v3 is a new baseline. The earlier arms (A to E, baseline Z) used v2: their results stand for v2 and must not be compared with
  v3 runs as if only the model or the library had changed.
- The static results already recorded are not recomputed. Run the checker again over old drafts and it will report more failures than
  the recorded ones (two checks are stricter).
- Packet size: task 9 grew from 40,400 to 46,300 characters (about 1,500 tokens); task 1 from 35,400 to 38,200.

## Not done

- No model has been run on v3. The next steps that need one: a v3 baseline (arm Z), and arm F on v3.
- Tasks 3, 5, 8 and 13 get the layout, notes and environment lists, but no tool or role-output facts of their own yet (task 3 and 5
  use roles and tools the spec does not yet describe in the same way).
