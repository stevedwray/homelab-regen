"""Find Ansible task keywords written where a module argument belongs.

check.py cannot see this and `ansible-playbook --syntax-check` does not either: it fails only when the task runs
("Unsupported parameters for module"). Typical cases: `register:` or `no_log:` indented under `copy:`, or
`- role: x` inside a `tasks:` list. Reads YAML only; runs nothing.

python3 harness/ansible_scan.py <output folder>
"""
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import ansible_yaml  # noqa: E402

# Task keywords that are never module arguments. Left out on purpose: vars, delay, retries, until, environment
# (some modules take them), and the include_*/import_* modules, which accept vars and tags.
KEYWORDS = {"register", "when", "notify", "no_log", "loop", "with_items", "become", "become_user",
            "ignore_errors", "changed_when", "failed_when", "tags", "delegate_to"}
TASK_KEYS = KEYWORDS | {"name", "args", "block", "rescue", "always", "listen", "vars", "environment", "check_mode",
                        "diff", "delay", "retries", "until", "loop_control", "run_once", "any_errors_fatal",
                        "throttle", "timeout", "module_defaults", "collections", "async", "poll", "connection"}
SKIP_MODULES = ("include_role", "import_role", "include_tasks", "import_tasks", "include_vars", "set_fact")


def _walk(tasks, found: list, where: str):
    for task in tasks or []:
        if not isinstance(task, dict):
            continue
        for part in ("block", "rescue", "always"):
            if isinstance(task.get(part), list):
                _walk(task[part], found, where)
        name = str(task.get("name", "?"))
        if "role" in task and not any(k in task for k in ("block",)):
            found.append(f"{where}: task '{name}' has `role:` in a task list (roles go under `roles:` or include_role)")
        for key, value in task.items():
            if key in TASK_KEYS or key.startswith("with_") or key == "role":
                continue
            if isinstance(value, dict) and not key.endswith(SKIP_MODULES):
                bad = sorted(a for a in value if a in KEYWORDS)
                if bad:
                    found.append(f"{where}: task '{name}' passes {', '.join(bad)} as an argument of {key}")


def scan_file(path: Path, root: Path) -> list[str]:
    where = str(path.relative_to(root))
    try:
        docs = list(ansible_yaml.load_all(path.read_text()))
    except (yaml.YAMLError, UnicodeDecodeError) as e:
        return [f"{where}: not valid YAML ({str(e).splitlines()[0][:80]})"] if path.suffix in (".yml", ".yaml") and "playbooks" in where else []
    found: list[str] = []
    for doc in docs:
        if not isinstance(doc, list):
            continue
        for item in doc:
            if not isinstance(item, dict):
                continue
            if "hosts" in item:                                   # a play
                for part in ("pre_tasks", "tasks", "post_tasks", "handlers"):
                    _walk(item.get(part), found, where)
            elif any(k in item for k in ("name", "block")):        # a role task file
                _walk([item], found, where)
    return found


def scan(output: Path) -> list[str]:
    out: list[str] = []
    for path in sorted(output.rglob("*")):
        if path.suffix in (".yml", ".yaml") and path.is_file() and "/flows/" not in str(path) and path.name != "stack.yaml":
            out += scan_file(path, output)
    return out


if __name__ == "__main__":
    problems = scan(Path(sys.argv[1]))
    print("\n".join(problems) or "no misplaced task keywords")
    sys.exit(1 if problems else 0)
