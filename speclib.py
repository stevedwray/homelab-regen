"""Read facts from the spec, and say what each task covers. Used by packet.py and check.py."""
import json
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent

# task number -> (service or None, extra spec files). A task with a service builds one guest.
TASKS = {
    1: ("step_ca", []), 2: ("apt_cacher", []), 3: ("technitium", []),
    4: (None, ["secrets"]), 5: ("openbao", ["bootstrap", "secrets"]), 6: (None, ["node", "bootstrap"]),
    7: ("proxy", []), 8: ("harbor", []), 9: ("authentik", []), 10: ("graylog", []), 11: ("ci_runner", []),
    12: ("egress", []), 13: (None, ["logging"]), 14: (None, ["signon"]),
}


def query(template: str, goal: str) -> list:
    """All solutions of goal, each as the JSON value of template (a list of terms; non-atomic terms become text)."""
    program = (
        "use_module(library(http/json)), "
        f"consult('{HERE}/spec/load'), "
        f"findall(Row, (({goal}), maplist([In_,Out_]>>((string(In_);number(In_);atom(In_)) -> Out_ = In_ ; "
        "(is_list(In_), maplist(atomic, In_)) -> Out_ = In_ ; term_to_atom(In_, Out_)), "
        f"{template}, Row)), Rows), json_write(current_output, Rows, [width(0)])"
    )
    run = subprocess.run(["swipl", "-q", "-g", program, "-t", "halt"], capture_output=True, text=True, check=True, timeout=60)
    if run.stderr:
        raise RuntimeError(run.stderr)
    return json.loads(run.stdout)


def one(template: str, goal: str):
    rows = query(f"[{template}]", goal)
    return rows[0][0] if rows else None


def column(template: str, goal: str) -> list:
    seen = []
    for (value,) in query(f"[{template}]", goal):
        if value not in seen:
            seen.append(value)
    return seen


def environment_names(service: str) -> list:
    """Every environment variable a deploy of this guest may read: [(NAME, kind, note)]. The one list the packet shows the builder
    and the validation environment defines, so they cannot drift apart."""
    out = []
    for key, name in query("[K, V]", f"secret_variable({service}, K, V)"):
        out.append((name, "secret", key.replace("_", " ")))
    for s, var in sorted(query("[S, V]", "value(S, address_variable, V)")):
        out.append((var.upper(), "address", "this guest" if s == service else f"{s.replace('_', '-')}'s address"))
    for (var,) in sorted(query("[V]", "value(S, gateway_variable, V)")):
        if var.upper() not in [n for n, _, _ in out]:
            out.append((var.upper(), "gateway", "a zone gateway"))
    for (var,) in sorted(query("[V]", "value(S, public_domain_variable, V)")):
        if var.upper() not in [n for n, _, _ in out]:
            out.append((var.upper(), "domain", "the lab's public domain"))
    node = one("V", f"value({service}, node, V)")
    if node:
        out.append(("PVE_ENV", "node", f"the wrapper's node name, here {node}; chooses certs/homelab-root.<PVE_ENV>.crt"))
    return out


def task_doc(task: int) -> Path:
    found = sorted((HERE / "docs").glob(f"task-{task:02d}-*.md"))
    if not found:
        raise SystemExit(f"no task sheet for task {task}")
    return found[0]
