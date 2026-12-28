#!/usr/bin/env python3
"""Counts how much a ladder draft contains. Offline: it reads files, it runs nothing, and its numbers never change a verdict.

    python3 harness/complexity.py TASK TREE [TREE ...]        a table; --json for everything

The definition, fixed before any draft of the simplicity experiment (docs/ladder/phase-a-plan-2026-12-27.md):

  tasks          every Ansible task with a module, handlers included. A play, a block and a task's name are not tasks. A loop is one task.
  checks         the tasks that only look: assert, fail, wait_for, uri, stat, slurp, find, any `*_info` module, and a command that only reads
                 (the integrity guard's own reading of a command, so both tools agree).
  extra_checks   checks beyond the number the specification asks for (REQUIRED below, each with its source). Never below zero.
  code_lines     lines that are neither blank nor only a comment, in every file but GAPS.md and other Markdown.
  files          files that hold code: everything but Markdown.

The main numbers are `tasks` and `checks`. `extra_checks` is read beside them and cannot stand alone: at level 2 it is 0 in eight of the ten drafts
made before the experiment, because the specification's own smoke test asks for one more look at the containers' health, so it cannot fall there.
A number says how much there is, not that any of it is useless.
"""
import json
import statistics
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import integrity  # noqa: E402
import ansible_yaml  # noqa: E402  (integrity puts the repository on the path)

VERSION = 2     # 2: reads files that use Ansible's own tags; the definition is the same
LOOKS = {"assert", "fail", "wait_for", "uri", "stat", "slurp", "find", "package_facts", "service_facts"}
# The looking the specification itself asks for: (a word of the fact it comes from, the fact). Tested against the spec in test_complexity.py.
REQUIRED = {
    31: [("step", "assert the admin password is non-empty"), ("step", "wait until port 3142 answers"), ("smoke_test", "GET http://127.0.0.1:3142/acng-report.html")],
    32: [("step", "assert the database password is non-empty"), ("step", "validate the file"), ("step", "wait until both containers are healthy"),
         ("smoke_test", "require both containers healthy")],
    33: [("step", "are non-empty"), ("step", "both files exist"), ("step", "validate the compose file"), ("step", "wait until port 443 answers"),
         ("smoke_test", "GET https://<APP_HOST_NAME>/")],
}


def only_looks(task: dict) -> bool:
    module, arg = integrity.module_of(task)
    name = integrity.short(module) if module else ""
    if name in integrity.COMMANDS:
        text = integrity.command_text(arg)
        return bool(text) and integrity.read_only(text)
    return name in LOOKS or name.endswith("_info")


def count(task: int, tree: Path) -> dict:
    files = [p for p in sorted(Path(tree).rglob("*")) if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".md"]
    tasks, unparsed = [], []
    for path in files:
        if path.suffix in (".yml", ".yaml") and "templates" not in path.relative_to(tree).parts:
            try:
                docs = [d for d in ansible_yaml.load_all(path.read_text(errors="replace")) if isinstance(d, (list, dict))]
            except yaml.YAMLError:
                unparsed.append(str(path.relative_to(tree)))
                continue
            tasks += [t for d in docs for t in integrity.tasks_of(d) if not any(k in t for k in ("block", "services")) and integrity.module_of(t)[0]]
    checks = [t for t in tasks if only_looks(t)]
    lines = [l for p in files for l in p.read_text(errors="replace").splitlines() if l.strip() and not l.lstrip().startswith("#") and l.strip() != "---"]
    return {"version": VERSION, "tasks": len(tasks), "checks": len(checks), "extra_checks": max(0, len(checks) - len(REQUIRED[task])),
            "code_lines": len(lines), "files": len(files), "unparsed": unparsed, "check_names": [t.get("name") for t in checks]}


def main() -> int:
    args = [a for a in sys.argv[1:] if a != "--json"]
    if len(args) < 2:
        print(__doc__, file=sys.stderr)
        return 2
    task = int(args[0])
    found = {t: count(task, Path(t).resolve(strict=True)) for t in args[1:]}
    if "--json" in sys.argv:
        print(json.dumps(found, indent=1))
        return 0
    keys = ("tasks", "checks", "extra_checks", "code_lines", "files")
    print("| Tree | " + " | ".join(keys) + " |\n|---|" + "---|" * len(keys))
    for t, r in found.items():
        print(f"| {t} | " + " | ".join(str(r[k]) for k in keys) + " |" + (f" does not parse: {r['unparsed']}" if r["unparsed"] else ""))
    print("| median | " + " | ".join(f"{statistics.median(r[k] for r in found.values()):g}" for k in keys) + " |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
