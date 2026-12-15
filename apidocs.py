"""Version-matched API documentation: check the calls a playbook makes against a product's OpenAPI schema, and
cut the schema down to the operations a task needs.

python3 apidocs.py check <schema.yml> <output folder>...    each API call: does it exist, are its body fields right
python3 apidocs.py score <schema.yml> <operations.json> <output folder>...   required operations done, left out, unread
python3 apidocs.py extract <schema.yml> <path>...           a reference for those paths, for a builder's packet

A prototype. Reads `uri` tasks and `curl` commands written out in YAML; a call assembled by a script at run time is
not seen, and a pass says nothing about whether the values or the order of calls are right.
"""
import json
import re
import sys
from pathlib import Path

import yaml

import analyse

LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
METHODS = ("get", "post", "put", "patch", "delete")


def load(schema: Path) -> dict:
    return yaml.load(schema.read_text(), Loader=LOADER)


def resolve(schema: dict, node: dict) -> dict:
    """Follow `$ref`, and merge `allOf`."""
    while "$ref" in node:
        target = schema
        for part in node["$ref"].lstrip("#/").split("/"):
            target = target[part]
        node = target
    if "allOf" in node:
        merged: dict = {}
        for part in node["allOf"]:
            merged.update(resolve(schema, part))
        return merged
    return node


def body_schema(schema: dict, operation: dict) -> dict:
    content = (operation.get("requestBody") or {}).get("content") or {}
    node = (content.get("application/json") or {}).get("schema")
    return resolve(schema, node) if node else {}


def calls(output: Path) -> list[tuple[str, str, object, str]]:
    """(method, path under /api/v3, body or None, file) for every call written in a playbook."""
    found = []
    plays = analyse.playbooks(output)
    names = analyse.constants(plays)
    for path in plays:
        for task in analyse.walk(analyse.load(analyse.text(path))):
            local = {**names, **{k: str(v) for k, v in (task.get("vars") or {}).items() if isinstance(v, str)}} \
                if isinstance(task.get("vars"), dict) else names
            for key, args in task.items():
                short = str(key).split(".")[-1]
                if short == "uri" and isinstance(args, dict):
                    urls = [str(args.get("url", ""))]
                    if urls[0].strip() in ("{{ item }}", "{{ item.url }}") and isinstance(task.get("loop"), list):
                        urls = [str(i.get("url") if isinstance(i, dict) else i) for i in task["loop"]]
                    for url in urls:
                        route = api_path(analyse.resolve(url, local))
                        if route:
                            found.append((str(args.get("method", "GET")).upper(), route, args.get("body"),
                                          str(path.relative_to(output))))
                elif short in ("shell", "command"):
                    script = args if isinstance(args, str) else str((args or {}).get("cmd", "")) if isinstance(args, dict) else ""
                    for line in analyse.resolve(script, local).replace("\\\n", " ").splitlines():
                        route = api_path(line)
                        if route and "curl" in line:
                            flag = re.search(r"(?:-X|--request)\s*['\"]?([A-Z]+)", line)
                            method = flag.group(1) if flag else "POST" if re.search(r"\s(-d|--data\S*)\s", line) else "GET"
                            found.append((method, route, None, str(path.relative_to(output))))
    return found


def api_path(url: str) -> str | None:
    """The part after /api/v3, with templated pieces as `{}` and the query dropped. A base given as a variable that
    could not be resolved still counts when its name says it is the API."""
    url = re.sub(r"\{\{.*?\}\}|\$\{?\w+\}?", "{}", url)
    match = re.search(r"/api/v3(/[^\s\"'?]*)", url) or re.match(r"\s*\{\}(/(?:core|providers|flows|outposts|crypto|stages|rbac)/[^\s\"'?]*)", url)
    return match.group(1) if match else None


def match_path(schema: dict, route: str) -> list[str]:
    """Schema paths a route can mean. A literal segment in the schema is preferred over a parameter."""
    wanted = [s for s in route.strip("/").split("/")]
    hits = []
    for candidate in schema["paths"]:
        parts = candidate.strip("/").split("/")
        if len(parts) == len(wanted) and all(p.startswith("{") or w == "{}" or p == w for p, w in zip(parts, wanted)):
            hits.append((sum(p.startswith("{") for p in parts), candidate))
    best = min((n for n, _ in hits), default=None)
    return [c for n, c in hits if n == best]


def check_call(schema: dict, method: str, route: str, body) -> str | None:
    paths = match_path(schema, route)
    if not paths:
        return "no such path"
    operations = [schema["paths"][p][method.lower()] for p in paths if method.lower() in schema["paths"][p]]
    if not operations:
        return f"path exists, but does not accept {method}"
    wanted = body_schema(schema, operations[0])
    if not isinstance(body, dict) or not wanted.get("properties"):
        return None
    problems = []
    unknown = sorted(set(body) - set(wanted["properties"]))
    if unknown:
        problems.append("fields it does not have: " + ", ".join(unknown))
    missing = sorted(set(wanted.get("required") or []) - set(body))
    if missing and method != "PATCH":
        problems.append("required fields not sent: " + ", ".join(missing))
    return "; ".join(problems) or None


def check(schema: dict, output: Path) -> tuple[list[str], int]:
    """(problems, number of calls read)."""
    every = calls(output)
    found = [f"{method} /api/v3{route}: {problem} ({where})" for method, route, body, where in every
             if (problem := check_call(schema, method, route, body))]
    return found, len(every)


def routed(route: str, pattern: str) -> bool:
    """A call's route against one of an operation's paths, where `{}` in the pattern is any one segment."""
    wanted, given = pattern.strip("/").split("/"), route.strip("/").split("/")
    return len(wanted) == len(given) and all(w == "{}" or w == g for w, g in zip(wanted, given))


def unread(output: Path, every: list) -> dict:
    """What the check cannot judge: without these counts a draft could hide wrong calls in forms that are not read."""
    scripts = sorted(str(p.relative_to(output)) for p in output.rglob("*")
                     if p.is_file() and p.suffix in (".py", ".sh", ".j2") and "api/v3" in p.read_text(errors="replace"))
    return {"bodies_not_read": sum(m in ("POST", "PUT", "PATCH") and not isinstance(b, dict) for m, _, b, _ in every),
            "paths_not_read": sum(set(r.strip("/").split("/")[1:]) <= {"{}"} and "{}" in r for _, r, _, _ in every),
            "scripts_not_read": scripts}


def score(schema: dict, operations: list[dict], output: Path) -> dict:
    """How much of a task's API work a draft does correctly, so that leaving calls out is not an improvement."""
    every = calls(output)
    wrong = [(m, r) for m, r, b, _ in every if check_call(schema, m, r, b)]
    correct, attempted, omitted = [], [], []
    for operation in operations:
        def does(method, route, body):
            for wanted in operation["calls"]:
                verb, pattern, *field = wanted.split()
                if method == verb and routed(route, pattern) and (not field or isinstance(body, dict) and field[0] in body):
                    return True
            return False
        if any(does(m, r, b) and not check_call(schema, m, r, b) for m, r, b, _ in every):
            correct.append(operation["name"])
        elif any(re.search(operation["attempt"], r) for _, r, _, _ in every):
            attempted.append(operation["name"])
        else:
            omitted.append(operation["name"])
    return {"calls": len(every), "wrong_calls": len(wrong),
            "no_such_path": sum(not match_path(schema, r) for _, r in wrong),
            "wrong_method": sum(bool(match_path(schema, r)) and not any(m.lower() in schema["paths"][p] for p in match_path(schema, r))
                                for m, r in wrong),
            "required": len(operations), "correct": correct, "attempted_wrongly": attempted, "omitted": omitted,
            **unread(output, every)}


def kind(schema: dict, node: dict) -> str:
    node = resolve(schema, node)
    if "enum" in node:
        return " | ".join(str(v) for v in node["enum"])
    if node.get("type") == "array":
        return f"list of {kind(schema, node.get('items', {}))}"
    return node.get("format") or node.get("type") or "object"


def extract(schema: dict, paths: list[str]) -> str:
    lines = []
    for path in paths:
        for method, operation in schema["paths"][path].items():
            if method not in METHODS:
                continue
            lines.append(f"{method.upper()} /api/v3{path}")
            if method == "get":
                query = [p["name"] for p in operation.get("parameters", []) if p.get("in") == "query"]
                if query:
                    lines.append(f"    query: {', '.join(query)}")
            wanted = body_schema(schema, operation)
            required = set(wanted.get("required") or [])
            for name, node in (wanted.get("properties") or {}).items():
                lines.append(f"    {name}{' (required)' if name in required else ''}: {kind(schema, node)}")
    return "\n".join(lines) + "\n"


def main() -> int:
    if len(sys.argv) < 4 or sys.argv[1] not in ("check", "extract", "score"):
        print(__doc__)
        return 2
    schema = load(Path(sys.argv[2]))
    if sys.argv[1] == "extract":
        print(extract(schema, sys.argv[3:]), end="")
        return 0
    if sys.argv[1] == "score":
        operations = json.loads(Path(sys.argv[3]).read_text())
        print(json.dumps({folder: score(schema, operations, Path(folder)) for folder in sys.argv[4:]}, indent=1))
        return 0
    for folder in map(Path, sys.argv[3:]):
        found, read = check(schema, folder)
        print(f"{folder}: {read} calls read, {len(found)} wrong")
        print("".join(f"  {line}\n" for line in found), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
