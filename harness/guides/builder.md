# How to work on a builder packet

Read the whole of `PACKET.md` first. It is the only source: if something is not in it, record it in `GAPS.md`.

## Mistakes to avoid

**1. Flow records in other guests' files.** A `flow_in(Destination, Source, Service, Why)` fact belongs in the file of its
**destination**, `flows/to/<destination hostname>.yaml`.

- Where this guest is the destination: the record goes in this guest's file.
- Where this guest is the **source**: the record goes in the **other** guest's file, delivered as an addition to
  `flows/to/<other hostname>.yaml`. These are easy to forget.
- A record never has the same guest as both `from` and `destination`.

Before finishing, list every `flow_in` fact that names this guest, as destination or as source, and confirm that each one
has a record in the right file and that no record exists without a fact.

**2. Secret and setting names.** Read only the names the packet gives this service in `secret_variable` and `value(...,
..._variable, ...)` facts. A name listed in `forbidden_variable` belongs to another system: never read it, not even as a
fallback.

**3. Never invent a variable.** Do not read an environment variable that the packet does not name. When the packet gives
a value (a proxy address, a list of hosts, a version, a port), write that value. When it gives neither a value nor a
variable, that is a gap: write it in `GAPS.md`.

**4. Ansible task layout.** `register`, `when`, `notify`, `no_log`, `loop`, `changed_when`, `failed_when` and `tags` are
keywords of the **task**, indented level with the module name, never under the module's arguments. `- role:` is valid only
under a play's `roles:` list; inside `tasks:` use `include_role`.

```yaml
- name: Write a file
  ansible.builtin.copy:
    dest: /etc/example
    content: "..."
  register: example_file      # level with the module name
  no_log: true
```

## Before you say you are done

Re-read each file you wrote against the four points above, then against every `step` and `setting` fact for this guest.
