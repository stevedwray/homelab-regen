"""Static analysis of builder output: what it reads at deploy time, what it writes, and whether the two connect.

Reads files only; runs nothing. Used by check.py. It does not execute Jinja: it resolves constant strings, constant
concatenations and plain `{{ name }}` references to such play variables, and nothing else.
"""
import re
from pathlib import Path

import yaml

import ansible_yaml

DOCUMENTS = {".md"}


def text(path: Path) -> str:
    return path.read_text(errors="replace") if path.is_file() else ""


def files(output: Path) -> list[Path]:
    return sorted(f for f in output.rglob("*") if f.is_file() and "__pycache__" not in f.parts)


def code(source: str) -> str:
    """The text without comments, so that naming something in order to warn against it is not a use of it."""
    source = re.sub(r"\{#.*?#\}", "", source, flags=re.S)
    lines = []
    for line in source.splitlines():
        if not line.lstrip().startswith(("#", "//", "--")):
            lines.append(re.sub(r"\s#\s.*$", "", line))
    return "\n".join(lines)


def is_shell(path: Path, source: str) -> bool:
    return path.suffix == ".sh" or bool(re.match(r"#!.*\b(ba)?sh\b", source.split("\n", 1)[0]))


def only_assignments(source: str) -> bool:
    body = [l.strip() for l in source.splitlines() if l.strip() and not l.lstrip().startswith("#")]
    return bool(body) and all(re.match(r"(export\s+)?[A-Za-z_]\w*=", l) for l in body)


# ---------------- what is read from the deployment environment ----------------

ENV_LOOKUP = re.compile(r"""lookup\(\s*['"](?:ansible\.builtin\.)?env['"]\s*,\s*['"](\w+)['"]"""
                        r"""|ansible_env(?:\.|\[['"])(\w+)"""
                        r"""|os\.(?:environ(?:\.get\(|\[)|getenv\()\s*['"](\w+)""")


def deployment_inputs(output: Path) -> dict[str, str]:
    """name -> first file that takes it from the environment of the machine running the deploy."""
    found: dict[str, str] = {}

    def add(name, where):
        found.setdefault(name, where)

    for path in files(output):
        if path.suffix in DOCUMENTS:
            continue
        where, source = str(path.relative_to(output)), text(path)
        body = code(source)
        for match in ENV_LOOKUP.finditer(body):
            add(next(g for g in match.groups() if g), where)
        if is_shell(path, source) and not only_assignments(source):
            assigned = set(re.findall(r"(?:^|;|\s)(?:local\s+|export\s+|readonly\s+|declare\s+\S+\s+)?([A-Za-z_]\w*)\+?=", body))
            assigned |= set(re.findall(r"\bfor\s+(\w+)\s+in\b", body)) | set(re.findall(r"\bread\s+(?:-\S+\s+(?:'[^']*'\s+)?)*(\w+)", body))
            for name in re.findall(r"\$\{?([A-Z][A-Z0-9_]+)", body.replace("$$", "")):
                if name not in assigned:
                    add(name, where)
        if path.name in ("stack.yaml", "terragrunt.hcl"):      # Terraform template variables
            for name in re.findall(r"\$\{(lab_\w+)\}", body):
                add(name, where)
        for name in re.findall(r"\{\{\s*(lab_(?:ip|fqdn|gw)_\w+)\b", body):   # taken from the inventory
            add(name, where)
    return found


FALLBACK = r"""(?:['"]\s*\)\s*\|\s*default\(\s*(?!['"]['"])|['"]\s*,\s*(?!['"]['"]))"""


def with_fallback(output: Path) -> set[str]:
    """Inputs whose every read supplies a non-empty value when the variable is unset."""
    bare, covered = set(), set()
    for path in files(output):
        if path.suffix in DOCUMENTS:
            continue
        body = code(text(path))
        for match in ENV_LOOKUP.finditer(body):
            name = next(g for g in match.groups() if g)
            (covered if re.match(FALLBACK, body[match.end(match.lastindex):]) else bare).add(name)
        for name, rule in re.findall(r"\$\{([A-Z][A-Z0-9_]+)(:?-[^}]+)?", body):
            (covered if rule else bare).add(name)
    return covered - bare


# ---------------- what the output writes ----------------

def walk(node):
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from walk(value)
    elif isinstance(node, list):
        for value in node:
            yield from walk(value)


def load(source: str):
    try:
        return list(ansible_yaml.load_all(source))
    except yaml.YAMLError:
        return []


def playbooks(output: Path) -> list[Path]:
    """Every file that is a list of plays, wherever it was put."""
    found = []
    for path in files(output):
        if path.suffix in (".yml", ".yaml"):
            docs = load(text(path))
            if docs and isinstance(docs[0], list) and any(isinstance(p, dict) and ("hosts" in p or "import_playbook" in p) for p in docs[0]):
                found.append(path)
    return found


CONSTANT = r"""(?:'[^']*'|"[^"]*")"""


def resolve(source: str, names: dict[str, str]) -> str:
    """Replace `{{ 'a' ~ 'b' }}` and `{{ name }}` where name is a constant; leave everything else alone."""
    def value(match):
        inner = match.group(1).strip()
        if re.fullmatch(rf"{CONSTANT}(\s*[~+]\s*{CONSTANT})*", inner):
            return "".join(part[1:-1] for part in re.findall(CONSTANT, inner))
        return names.get(inner, match.group(0))
    for _ in range(3):
        source = re.sub(r"\{\{(.*?)\}\}", value, source)
    return source


def constants(plays: list[Path]) -> dict[str, str]:
    names: dict[str, str] = {}
    for path in plays:
        for mapping in walk(load(text(path))):
            for key, value in (mapping.get("vars") or {}).items() if isinstance(mapping.get("vars"), dict) else []:
                if isinstance(value, (str, int, bool)):
                    names[key] = str(value)
    return {k: resolve(v, names) for k, v in names.items()}


def written(output: Path) -> list[tuple[str, str, str]]:
    """(where it is defined, destination, content) for every file the output puts on a guest or ships as a template."""
    plays = playbooks(output)
    names = constants(plays)
    templates, found = {}, []
    for path in plays:
        for task in walk(load(text(path))):
            for key, args in task.items():
                if key.split(".")[-1] not in ("copy", "template") or not isinstance(args, dict):
                    continue
                dest = resolve(str(args.get("dest", "")), names)
                if isinstance(args.get("content"), str):
                    found.append((str(path.relative_to(output)), dest, resolve(args["content"], names)))
                elif args.get("src"):
                    templates[Path(str(args["src"])).name] = dest
    for path in files(output):
        if path not in plays and path.suffix not in DOCUMENTS:
            found.append((str(path.relative_to(output)), templates.get(path.name, str(path.relative_to(output))),
                          resolve(text(path), names)))
    return found


def env_files(artifacts) -> dict[str, set[str]]:
    """destination -> variable names, for files a service reads. The node's own `export X=` additions are not these."""
    found: dict[str, set[str]] = {}
    for where, dest, content in artifacts:
        body = [l.strip() for l in code(content).splitlines() if l.strip() and not l.strip().startswith("{%")]
        keys = {m.group(1) for l in body if (m := re.match(r"([A-Za-z_]\w*)=", l))}
        if keys and any(l.startswith("export ") for l in body):
            continue
        named = "env" in Path(dest).name.lower() or "env_file" in dest
        if keys and (named or all("=" in l or l.startswith("{{") for l in body)) and not Path(dest).name.endswith((".sh", ".py", ".conf", ".service", ".timer")):
            found.setdefault(dest, set()).update(keys)
    return found


def compose_files(artifacts) -> list[tuple[str, str, dict | None]]:
    """(where, raw text without comments, parsed document or None) for every compose file."""
    found = []
    for where, _, content in artifacts:
        if not re.search(r"^services:\s*$", content, re.M):
            continue
        # template comments can span lines and statement lines are not YAML
        plain = "\n".join(l for l in re.sub(r"\{#.*?#\}", "", content, flags=re.S).splitlines()
                          if not l.strip().startswith("{%"))
        try:
            doc = yaml.safe_load(re.sub(r"\{\{.*?\}\}", "JINJA", plain))
        except yaml.YAMLError:
            doc = None
        found.append((where, code(plain), doc if isinstance(doc, dict) and isinstance(doc.get("services"), dict) else None))
    return found


def undefined_interpolations(raw: str, defined: set[str]) -> list[str]:
    """Compose `${X}` with no default that no environment file of the output defines."""
    wanted = re.findall(r"(?<!\$)\$\{([A-Za-z_]\w*)(:?[-+][^}]*|:?\?[^}]*)?\}", raw)
    return sorted({name for name, rule in wanted if (not rule or "?" in rule) and name not in defined})


def container_variables(service: dict, envs: dict[str, set[str]]) -> set[str]:
    environment = service.get("environment") or {}
    names = set(environment) if isinstance(environment, dict) else {str(e).split("=", 1)[0] for e in environment}
    wanted = service.get("env_file") or []
    for entry in [wanted] if isinstance(wanted, (str, dict)) else wanted:
        path = str(entry.get("path") if isinstance(entry, dict) else entry)
        for dest, keys in envs.items():
            if Path(dest).name == Path(path).name or path == "JINJA":
                names |= keys
    return names
