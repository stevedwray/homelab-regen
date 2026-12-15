"""Second version of the API evaluation (apidocs.py is unchanged, so earlier results can still be reproduced).

What it adds to apidocs.py:
  - calls written inside Python, shell, heredocs and any other text a draft ships (embedded scripts), not only `uri`
    tasks and `curl` lines in a playbook;
  - authentik blueprints, read as the create calls they stand for, with their fields checked against the REST body;
  - four outcomes for each required operation instead of three: correct, incorrect, unevaluable, omitted. A draft
    that built its calls where this cannot read them is `unevaluable`, which is neither a pass nor a fail.

python3 apiscan.py [--indirect] score <schema.yml> <operations.json> <output folder>...
python3 apiscan.py calls <schema.yml> <output folder>...

Limits, stated so that a result is not read as more than it is. A call found in a script has its method and path
checked, not its body, unless the body is a literal beside it. A blueprint is checked against the REST fields of the
same object, which is how the authentik documentation describes them, not against a blueprint schema this corpus does
not hold. Values, order and idempotence are not judged.
"""
import json
import re
import sys
import textwrap
from pathlib import Path

import yaml

import analyse
import apidocs

BLUEPRINT_ROUTES = {
    "authentik_core.user": "/core/users/", "authentik_core.group": "/core/groups/",
    "authentik_core.application": "/core/applications/", "authentik_core.token": "/core/tokens/",
    "authentik_flows.flow": "/flows/instances/", "authentik_flows.flowstagebinding": "/flows/bindings/",
    "authentik_stages_identification.identificationstage": "/stages/identification/",
    "authentik_stages_password.passwordstage": "/stages/password/",
    "authentik_stages_user_login.userloginstage": "/stages/user_login/",
    "authentik_providers_ldap.ldapprovider": "/providers/ldap/", "authentik_rbac.role": "/rbac/roles/",
    "authentik_outposts.outpost": "/outposts/instances/", "authentik_crypto.certificatekeypair": "/crypto/certificatekeypairs/",
}
TEXT = {".yml", ".yaml", ".py", ".sh", ".j2", ".json", ".hcl", ".tpl", ".txt", ".cfg", ".conf", ".env", ""}
ROOTS = ("core", "providers", "flows", "outposts", "crypto", "stages", "rbac", "managed", "sources", "policies",
         "propertymappings", "authenticators")
METHOD = re.compile(r"""\b(GET|POST|PUT|PATCH|DELETE)\b|requests\.(get|post|put|patch|delete)\(|\.(get|post|put|patch|delete)\(\s*f?['"]|-X\s*['"]?([A-Z]+)""")
INDIRECT = False      # also read a route given as a bare YAML value (`api_path: flows/bindings/`); off in the first reading
ROUTE = re.compile(r"""(?:/api/v3|["'`}/])\s*/?((?:%s)/(?:\{\{.*?\}\}|[A-Za-z0-9_\-/{}$.%%\[\]])*)""" % "|".join(ROOTS))
ROUTE_VALUE = re.compile(r"""[A-Za-z_]+:\s+((?:%s)/[A-Za-z0-9_\-/{}$.%%]*)\s*$""" % "|".join(ROOTS))
PREFIX = re.compile(r"(?:^|[\s(=:_$])(get|post|put|patch|delete)\W*$", re.I)
FILE_ENDING = re.compile(r"\.(ya?ml|md|sh|py|j2|json|hcl|tf|txt|crt|pem|key)$")


def source_files(output: Path):
    return [p for p in analyse.files(output) if p.suffix in TEXT and p.suffix != ".md"]


def normal(route: str) -> str:
    route = re.sub(r"\{\{.*?\}\}|\$\{[^}]*\}|\$\w+|\{[^}]*\}|%s|%\(\w+\)s", "{}", route)
    route = re.sub(r"\{[^}]*$|\[[^\]]*$", "{}", route)           # an expression cut short by the end of the match
    return "/" + route.strip("/") + "/" if route.strip("/") else "/"


def in_text(path: Path, output: Path) -> list[dict]:
    """Calls named in a file's text: a route in a URL context, with the nearest HTTP method within three lines."""
    body = analyse.code(analyse.text(path))
    if "api/v3" not in body and "/api" not in body and not re.search(r"(?i)authentik|ak_api|api_base|\bAPI\b", body):
        return []
    lines = body.splitlines()
    found = []
    for number, line in enumerate(lines):
        found_here = list(ROUTE.finditer(line))
        if INDIRECT and not found_here:
            found_here = list(ROUTE_VALUE.finditer(line))
        for match in found_here:
            raw = match.group(1).split("?")[0]
            if FILE_ENDING.search(raw) or "/flows/to/" in "/" + raw or raw.startswith("flows/to"):
                continue
            window = lines[max(0, number - 3): number + 4]
            candidates = [(abs(i - min(3, number)), m) for i, w in enumerate(window) for m in [METHOD.search(w)] if m]
            method = None
            nearby = PREFIX.search(line[:match.start(1)].rstrip("\"'` /").rstrip("/") + "") or PREFIX.search(line[:match.start()])
            if nearby:                       # `post "/core/users/"`, `api_get(`: a helper named for its method
                method = nearby.group(1).upper()
            elif candidates:
                _, chosen = min(candidates, key=lambda c: c[0])
                method = next(g for g in chosen.groups() if g).upper()
            elif re.search(r"\s(-d|--data\S*)\s", line):
                method = "POST"
            found.append({"method": method, "route": normal(raw), "body": None, "via": "script",
                          "file": str(path.relative_to(output)), "line": number + 1})
    return found


LOADER = type("Tolerant", (yaml.SafeLoader,), {})
LOADER.add_multi_constructor("!", lambda loader, suffix, node: f"<{suffix}>")


def blueprints(path: Path, output: Path) -> list[dict]:
    """Each `- model: authentik_x.y` entry of an embedded blueprint, as the create call it stands for."""
    lines = analyse.text(path).splitlines()
    found = []
    for number, line in enumerate(lines):
        entry = re.match(r"(\s*)-\s+model:\s*['\"]?(authentik_[\w.]+)", line)
        if not entry:
            continue
        indent, model = len(entry.group(1)), entry.group(2)
        block = [line]
        for follow in lines[number + 1:]:
            if follow.strip() and len(follow) - len(follow.lstrip()) <= indent:
                break
            block.append(follow)
        text = re.sub(r"\{\{.*?\}\}", "x", textwrap.dedent("\n".join(block)))
        try:
            entry_data = (yaml.load(text, Loader=LOADER) or [{}])[0]
        except yaml.YAMLError:
            entry_data = {}
        fields = {}
        for key in ("identifiers", "attrs"):
            if isinstance(entry_data.get(key), dict):
                fields.update(entry_data[key])
        route = BLUEPRINT_ROUTES.get(model)
        found.append({"method": "POST", "route": route, "model": model, "body": fields or None, "via": "blueprint",
                      "file": str(path.relative_to(output)), "line": number + 1})
    return found


def collect(output: Path) -> list[dict]:
    """Every call the draft's files show, from every reader, with duplicates of one call in one file removed."""
    found = [{"method": m, "route": normal(r), "body": b, "via": "task", "file": f, "line": 0}
             for m, r, b, f in apidocs.calls(output)]
    for path in source_files(output):
        found += in_text(path, output) + blueprints(path, output)
    seen, kept = set(), []
    for call in found:                                  # tasks come first, so their bodies win over a text reading
        key = (call["method"] or "?", call["route"], call["file"], call["via"] == "blueprint", call.get("model"))
        if call["via"] == "script" and (call["method"] or "?", call["route"], call["file"], False, None) in seen:
            continue
        if key not in seen:
            seen.add(key)
            kept.append(call)
    return kept


def judge(schema: dict, call: dict) -> str | None:
    """None when the call is right, a reason when it is wrong, 'unknown' when it cannot be judged (no method, no route)."""
    if call["route"] is None:
        return "unmapped"
    if call["method"] is None:
        return "unknown" if apidocs.match_path(schema, call["route"]) else "no such path"
    return apidocs.check_call(schema, call["method"], call["route"], call["body"])


def operation_done(operation: dict, call: dict) -> bool:
    for wanted in operation["calls"]:
        verb, pattern, *field = wanted.split()
        if call["method"] == verb and apidocs.routed(call["route"], pattern) and \
                (not field or isinstance(call["body"], dict) and field[0] in call["body"]):
            return True
    return False


def score(schema: dict, operations: list[dict], output: Path) -> dict:
    every = collect(output)
    verdict = [(c, judge(schema, c)) for c in every]
    judged = [(c, v) for c, v in verdict if v not in ("unknown", "unmapped")]
    wrong = [(c, v) for c, v in judged if v]
    correct, incorrect, unevaluable, omitted = [], [], [], []
    routes = [c["route"] for c, _ in judged if c["method"] and c["route"]]
    for operation in operations:
        patterns = {w.split()[1] for w in operation["calls"]}
        if any(operation_done(operation, c) and not v for c, v in judged):
            correct.append(operation["name"])
        elif any(c["method"] and any(apidocs.routed(c["route"], p) for p in patterns) for c, _ in judged) \
                or any(re.search(operation["attempt"], r) for r in routes):
            incorrect.append(operation["name"])
        elif any(c["via"] == "blueprint" and c["route"] and any(apidocs.routed(c["route"], p.rsplit("/{}", 1)[0] + "/")
                 or p.startswith(c["route"]) for p in patterns) for c in every) \
                or any(c["method"] is None and c["route"] and any(apidocs.routed(c["route"], p) for p in patterns) for c in every) \
                or any(c["route"] is None for c in every):
            unevaluable.append(operation["name"])
        else:
            omitted.append(operation["name"])
    via = {}
    for c in every:
        via[c["via"]] = via.get(c["via"], 0) + 1
    return {"required": len(operations), "calls": len(every), "judged": len(judged), "wrong_calls": len(wrong),
            "by_source": via, "correct": correct, "incorrect": incorrect, "unevaluable": unevaluable, "omitted": omitted,
            "wrong": [f"{c['method']} {c['route']} ({c['via']}, {c['file']}): {v}" for c, v in wrong]}


def main() -> int:
    global INDIRECT
    if "--indirect" in sys.argv:
        sys.argv.remove("--indirect")
        INDIRECT = True
    if len(sys.argv) < 4 or sys.argv[1] not in ("score", "calls"):
        print(__doc__)
        return 2
    schema = apidocs.load(Path(sys.argv[2]))
    if sys.argv[1] == "calls":
        for folder in map(Path, sys.argv[3:]):
            for c in collect(folder):
                print(f"{c['via']:9} {c['method'] or '?':6} {c['route']}  {judge(schema, c) or 'ok'}  {c['file']}")
        return 0
    operations = json.loads(Path(sys.argv[3]).read_text())
    print(json.dumps({f: score(schema, operations, Path(f)) for f in sys.argv[4:]}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
