"""Derive a research checklist for a task from the Prolog spec, without a model. A prototype.

python3 checklist.py <task> [--schema openapi.yml] [--gaps]

The checklist names topics to look up and gives no answer: no route, method, field or value. What the spec states as
facts (images and their versions, roles, settings, secrets, dependencies, the smoke test) is turned into topics. What
the spec states only as prose (the steps) is read for object names, which is the weak part: with `--schema`, the
objects are the nouns of the product's OpenAPI paths that the step text mentions; without one, a short list of common
nouns is used. `--gaps` prints what the spec would need to say as facts for each part to be derived and not guessed.
"""
import re
import sys
from pathlib import Path

import apidocs
import corpus_api
from speclib import TASKS, column, query

COMMON = ["user", "group", "role", "permission", "token", "session", "setting", "zone", "record", "policy", "secret",
          "mount", "certificate", "keypair", "flow", "stage", "provider", "application", "outpost", "tenant", "repository",
          "project", "registry", "auth method", "account"]
MODULES = {r"compose": "the Docker Compose module of the community.docker collection", r"\buri\b|API|POST|GET": "the uri module",
           r"systemd|timer|unit": "the systemd module", r"\bapt\b|package list": "the apt module",
           r"handler|restart on change|recreate": "handlers and when they run", r"no_log": "no_log on tasks that carry secrets",
           r"template|write .*conf": "the template and copy modules (mode, owner, validate)"}
ORDER = re.compile(r"(?i)\b(first|last|before|after|only when|only if|fail first|then)\b")


def product(image: str) -> tuple[str, str]:
    path, _, version = image.partition(":")
    name = " ".join(path.split("/")[-2:])
    return name, version or "unpinned"


def facts(service: str) -> dict:
    return {
        "images": column("I", f"image({service}, I)"),
        "roles": column("R", f"uses_role({service}, R)"),
        "settings": column("N", f"software_setting({service}, N)"),
        "secrets": column("N", f"requires_secret({service}, N, _)"),
        "needs": column("N", f"(depends_on({service}, P), stack_name(P, N) ; depends_on_stack({service}, N))"),
        "provides": [(n, p, pr) for n, p, pr in query("[N, P, Pr]", f"provides({service}, N, P, Pr)")],
        "steps": [(n, t) for n, t in query("[N, T]", f"step({service}, N, T)")],
        "smoke": column("T", f"smoke_test({service}, T)"),
    }


def objects(text: str, schema: dict | None) -> list[str]:
    """Object names a step's prose mentions: nouns of the schema's paths if there is a schema, else a common list."""
    words = text.lower()
    names = sorted({corpus_api.noun(p) for p in schema["paths"]}) if schema else COMMON
    return [n for n in names if re.search(rf"\b{re.escape(n.lower())}s?\b", words)]


def build(task: int, schema: dict | None = None) -> tuple[str, dict]:
    service, extra = TASKS[task]
    if not service:
        return "", {"no service": extra}
    f = facts(service)
    lines, used = [], {}

    versions = [product(i) for i in f["images"]]
    lines += [f"{len(lines) + 1}. Technologies and versions: " + "; ".join(f"{n} {v}" for n, v in versions) +
              ". For each, find what its documentation for that version says about the steps below, and note anything that "
              "changed between versions near this one."]
    used["technologies"] = len(versions)

    api_steps = [(n, t) for n, t in f["steps"] if re.search(r"through the API|\bAPI\b.*\b(POST|GET)\b|POST /|GET http|by POST", t)]
    areas = list(dict.fromkeys(a for _, t in api_steps for a in objects(t, schema)))
    if areas:
        lines += [f"{len(lines) + 1}. API operation areas (steps {', '.join(str(n) for n, _ in api_steps)}): " +
                  "; ".join(areas) + ". For each: how a script authenticates, how an object is created, found and changed, "
                  "which fields it needs, and what a repeat run must check first so that it creates only what is missing."]
    used["api areas"] = len(areas)

    if f["settings"]:
        lines += [f"{len(lines) + 1}. Application-specific configuration: the settings the spec names for the software "
                  f"({len(f['settings'])} of them). Confirm, for this version, that each name is the one the software reads, "
                  "which container reads it, and which are only for first start."]
    used["settings"] = len(f["settings"])

    links = [f"{n} (a service it depends on)" for n in f["needs"]] + [f"{n}, port {p} ({pr}) (it provides)" for n, p, pr in f["provides"]]
    if links:
        lines += [f"{len(lines) + 1}. Dependencies and integration points: " + "; ".join(links) + ". Find how each connection is "
                  "authenticated and encrypted, and what the software does when the other end is not ready."]
    used["integration points"] = len(links)

    wanted = [m for pattern, m in MODULES.items() if any(re.search(pattern, t) for _, t in f["steps"])]
    if f["roles"] or wanted:
        lines += [f"{len(lines) + 1}. Ansible: the carried roles {', '.join(f['roles']) or 'none'} (read what the packet says each "
                  "does and takes); and " + ", ".join(wanted) + ". Check what each does in check mode, on a repeat run, and when "
                  "it reports changed."]
    used["ansible"] = len(f["roles"]) + len(wanted)

    ordered = [n for n, t in f["steps"] if ORDER.search(t)]
    if ordered:
        lines += [f"{len(lines) + 1}. Execution order and prerequisites: steps {', '.join(str(n) for n in ordered)} state an order or a "
                  "condition. Find what has to exist before each runs (a health check, a file, a token) and what happens if it does not."]
    used["ordering"] = len(ordered)

    if f["smoke"] or f["secrets"]:
        lines += [f"{len(lines) + 1}. Validation and credentials: how to show that the result works (the spec's smoke test asks for "
                  f"{len(f['smoke'])} check), and how the {len(f['secrets'])} secrets it needs are given to the software without "
                  "appearing in logs or process lists."]
    used["validation"] = len(f["smoke"]) + len(f["secrets"])

    lines += ["For each item, search for the action in plain words and for the object's name. Open the page that describes the "
              "request or setting, not only the guide that mentions it. Use only what the pages say. In GAPS.md under \"Research\", "
              "write a line per item: what you looked up and which page answered, or that you could not find it."]
    return "\n".join(lines) + "\n", used


MISSING = {
    "api areas": "api_area(Service, Product, Area): the objects a step creates through an API, so that they are facts and not "
                 "read from prose; with product/2 naming the schema or API document to use.",
    "technologies": "product(Service, Name, Version, DocComponent): which documentation component covers each image, so a "
                    "checklist can point at it and a coverage check can run before a task.",
    "ordering": "requires(Step, Condition): the condition each step waits for, as a fact rather than words such as 'last'.",
    "validation": "acceptance(Service, Check): what a working result looks like in terms a test can run, beyond the smoke test.",
    "ansible": "module_use(Service, Step, Module): the module each step is expected to use.",
}


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        print(__doc__)
        return 2
    schema = apidocs.load(Path(sys.argv[sys.argv.index("--schema") + 1])) if "--schema" in sys.argv else None
    if schema is not None:
        args = [a for a in args if a != sys.argv[sys.argv.index("--schema") + 1]]
    text, used = build(int(args[0]), schema)
    print(text, end="")
    if "--gaps" in sys.argv:
        print("\nParts derived from facts, with how many facts each used:")
        for k, v in used.items():
            print(f"  {k}: {v}" + ("" if v else "   <- nothing derivable"))
        print("Facts that would make the weak parts derivable:")
        for k in MISSING:
            print(f"  - {MISSING[k]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
