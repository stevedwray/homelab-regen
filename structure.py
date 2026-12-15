"""Checks on how the output is put together: settings that are written but never take effect, the order in which a
playbook does things, and where files were put. Reads files only. Used by check.py.

Which Ansible forms take effect was tested with ansible-core 2.22.1 (2026-12-15): `environment` under `vars:` of a role,
include_role or task sets nothing; `environment` as a keyword on include_role is refused; `apply:` on include_role and
a keyword on import_role work.
"""
import json
import re
from pathlib import Path

import yaml

import analyse

# how the steps of spec/stacks/ say a role is applied; a mention in passing must not count. A role not listed is found by
# its own name, and one no step names is not ordered
ROLE_WORDS = {"lxc_base": r"apply the base role", "docker_base": r"Docker base role", "lxc_tls": r"apply the certificate role",
              "portainer_agent_retire": r"retire the container-management agent"}


# ---------------- settings with no effect ----------------

def duplicate_keys(output: Path) -> list[str]:
    """A key written twice in one mapping: the loader keeps the last and drops the first without a word."""
    found = []
    for path in analyse.files(output):
        if path.suffix not in (".yml", ".yaml"):
            continue
        try:
            nodes = list(yaml.compose_all(analyse.text(path), Loader=yaml.SafeLoader))
        except yaml.YAMLError:
            continue                       # "parses" reports it
        stack, visited = [n for n in nodes if n], set()
        while stack:
            node = stack.pop()
            if id(node) in visited:
                continue
            visited.add(id(node))
            if isinstance(node, yaml.MappingNode):
                seen = set()
                for key, value in node.value:
                    name = key.value if isinstance(key, yaml.ScalarNode) else None
                    if name in seen and name != "<<":
                        found.append(f"duplicate key '{name}' in {path.relative_to(output)} line "
                                     f"{key.start_mark.line + 1}: the earlier value is discarded")
                    seen.add(name)
                    stack.append(value)
            elif isinstance(node, yaml.SequenceNode):
                stack.extend(node.value)
    return sorted(found)


def module(task: dict, *names: str):
    """The arguments of a task that uses one of these modules, short or fully qualified; else None."""
    for key, value in task.items():
        if str(key).split(".")[-1] in names:
            return value
    return None


def ineffective_environment(output: Path) -> list[str]:
    found = []
    for path in analyse.files(output):
        if path.suffix not in (".yml", ".yaml"):
            continue
        where = path.relative_to(output)
        for mapping in analyse.walk(analyse.load(analyse.text(path))):
            label = mapping.get("role") or mapping.get("name") or "a play or task"
            args = module(mapping, "include_role", "import_role")
            if isinstance(args, dict):
                label = args.get("name") or label
            if isinstance(mapping.get("vars"), dict) and "environment" in mapping["vars"]:
                found.append(f"{where}: `environment` under vars of '{label}' sets no environment")
            if module(mapping, "include_role") is not None and "environment" in mapping:
                found.append(f"{where}: `environment` on include_role '{label}' is refused by Ansible; use apply:")
    return sorted(set(found))


# ---------------- order ----------------

def flatten(items, folder: Path, seen: frozenset = frozenset()) -> list[tuple[str | None, dict]]:
    """(role name or None, task) in the order written, through blocks and included task files."""
    events = []
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        if "block" in item:
            events += flatten(item["block"], folder, seen) + flatten(item.get("always"), folder, seen)
            continue
        role = module(item, "include_role", "import_role")
        if isinstance(role, dict):
            events.append((str(role.get("name")), item))
            continue
        included = module(item, "include_tasks", "import_tasks")
        if included is not None:
            name = included.get("file") if isinstance(included, dict) else included
            target = folder / str(name)
            if target.is_file() and target not in seen:
                events += flatten((analyse.load(analyse.text(target)) or [None])[0], target.parent, seen | {target})
                continue
        events.append((None, item))
    return events


def sequence(playbook: Path) -> list[tuple[str | None, dict]]:
    """The order Ansible runs a playbook: pre_tasks, roles, tasks, post_tasks, one play after another."""
    events = []
    for doc in analyse.load(analyse.text(playbook))[:1]:
        for play in doc if isinstance(doc, list) else []:
            if not isinstance(play, dict):
                continue
            events += flatten(play.get("pre_tasks"), playbook.parent)
            for entry in play.get("roles") or []:
                name = entry.get("role") or entry.get("name") if isinstance(entry, dict) else entry
                events.append((str(name), entry if isinstance(entry, dict) else {}))
            events += flatten(play.get("tasks"), playbook.parent) + flatten(play.get("post_tasks"), playbook.parent)
    return events


def starts_stack(task: dict) -> bool:
    args = module(task, "docker_compose_v2", "docker_compose")
    if args is not None:
        return not isinstance(args, dict) or args.get("state", "present") == "present"
    command = module(task, "command", "shell")
    return command is not None and bool(re.search(r"\bcompose\b.*\bup\b", json.dumps(command)))


def guard(task: dict) -> bool:
    return any(module(task, name) is not None for name in ("assert", "fail", "stat")) or "failed_when" in task


def ordering(playbook: Path, roles: list[str], steps: list[tuple[int, str]], names: dict[str, str]) -> list[str]:
    """What the numbered steps of the spec say about order, compared with the order the playbook runs."""
    events = sequence(playbook)
    at: dict[str, list[int]] = {}
    for i, (role, _) in enumerate(events):
        if role in roles:
            at.setdefault(role, []).append(i)
    step_of, last = {}, set()
    for role in roles:
        words = ROLE_WORDS.get(role, rf"\b{role}\b")
        numbers = sorted((n, text) for n, text in steps if re.search(words, text))
        if numbers:
            step_of[role] = numbers[0][0]
            if numbers[0][1].startswith("last:"):
                last.add(role)
    found = []
    for role in sorted(last & set(at)):
        after = [events[i] for i in range(at[role][0] + 1, len(events)) if events[i][0] != role]
        if after:
            what = after[0][0] or str(after[0][1].get("name", "a task"))
            found.append(f"order: role {role} must be applied last, but {len(after)} tasks or roles run after it "
                         f"(first: {what})")
    for a in sorted(at):
        for b in sorted(at):
            first = (step_of.get(a, 0), a != "lxc_base") < (step_of.get(b, 0), b != "lxc_base")
            same_step_pair = step_of.get(a) == step_of.get(b) and (a, b) != ("lxc_base", "docker_base")
            if a in step_of and b in step_of and b not in last and first and not same_step_pair and at[a][0] > at[b][0]:
                found.append(f"order: role {a} (step {step_of[a]}) must run before role {b} (step {step_of[b]})")

    body = lambda task: analyse.resolve(json.dumps(task, default=str), names)

    def before(limit_step: int) -> list[dict]:
        """Tasks that run before the first role belonging to a later step."""
        # a role that must be last and is not has its own finding: one cause, reported once
        later = [at[r][0] for r in at if step_of.get(r, 0) > limit_step and r not in last]
        return [t for role, t in events[:min(later)] if role is None] if later else [t for r, t in events if r is None]

    for number, text in steps:
        if "before any role" in text and "homelab-root" in text:
            if not any(guard(t) and "homelab-root" in body(t) for t in before(0)):
                found.append(f"order: the root certificate is not checked before the first role (step {number})")
        if re.search(r"^assert\b.*before anything is written|; assert\b.*before anything is written", text):
            if not any(module(t, "assert", "fail") is not None and "homelab-root" not in body(t) for t in before(number)):
                found.append(f"order: nothing asserts the secrets before the roles of later steps run (step {number})")
        if "dump the database" in text:
            dumps = [i for i, (_, t) in enumerate(events) if "pg_dump" in body(t) or "mongodump" in body(t)]
            starts = [i for i, (_, t) in enumerate(events) if starts_stack(t)]
            if dumps and starts and min(starts) < min(dumps):
                found.append(f"order: the stack is started before the database is dumped (step {number})")
    return found


# ---------------- where files are ----------------

def locate(output: Path, wanted: Path) -> Path | None:
    """A file of the wanted name somewhere else in the output: the one whose folders match best."""
    name = wanted.name
    others = []
    for path in analyse.files(output):
        if path == wanted:
            continue
        if name == "guests.yaml":          # often delivered as an addition: guests.yaml.entry, guests-addition.yaml
            match = path.name.startswith("guests") and path.suffix != ".md"
        elif path.suffix in (".yml", ".yaml") and wanted.suffix in (".yml", ".yaml"):
            match = path.stem == wanted.stem
        else:
            match = path.name == name
        if match:
            others.append(path)

    def shared(path: Path) -> int:
        count = 0
        for a, b in zip(reversed(path.parts[:-1]), reversed(wanted.parts[:-1])):
            if a != b:
                break
            count += 1
        return count

    return min(others, key=lambda p: (-shared(p), len(p.parts), str(p)), default=None)
