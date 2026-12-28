#!/usr/bin/env python3
"""Compares the exact values in a ladder draft with the specification they were copied from. Offline: it reads files, it runs nothing.

    python3 harness/exact_values.py TASK TREE [TREE ...]        a table; --json for everything

The authority is the Prolog spec, read here through speclib: never the draft's own check, comment or GAPS.md, and never a list typed into this
file. The draft is parsed first (YAML values, loops and simple variables resolved, comments dropped), so a value only counts where it takes effect.

Three findings, kept apart:

  damaged      a word that is almost a specified value: a character or two different, or cut short with an ellipsis. A copy went wrong. This is the
               candidate for a transcription error.
  different    a file the specification gives a mode or an owner for has another one. A person decides: copied wrongly, or chosen.
  not_seen     a specified value that is nowhere in the parsed draft. Usually honest (built from parts, or a default); a person reads it.

A finding never changes a verdict: the acceptance tests decide whether a draft works, and this says what kind of mistake it holds. The class
"transcription error" is defined in docs/evaluator-versions-and-classification.md.
"""
import json
import re
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO), str(REPO / "harness")]
import ansible_yaml  # noqa: E402
import integrity  # noqa: E402
from ladder.levels import LEVELS  # noqa: E402
from speclib import query  # noqa: E402

VERSION = 2     # 2: reads files that use Ansible's own tags (`!unsafe`, `!vault`) instead of falling back to their text
WORD = re.compile(r"[A-Za-z0-9_…./:@-]+")
PATH = re.compile(r"(?<![\w/:.])/[\w.-]+(?:/[\w.-]+)+")
NAME = re.compile(r"\b[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+\b")
OWNERS = re.compile(r"(?<![\d.:])\d{2,}:\d{2,}\b")
SETTING = re.compile(r"\b([A-Z][A-Za-z]+):(?=[ `])")


# ---------------- what the specification says ----------------

def specified(task: int) -> dict[str, str]:
    """{exact value: where the spec states it}. Read from the facts by shape; nothing is listed by hand."""
    s = LEVELS[task]["service"]
    out: dict[str, str] = {}

    def add(value, where):
        out.setdefault(str(value).rstrip("."), where)
    for (name,) in query("[N]", f"ladder_env({s}, N, _, _)"):
        add(name, "ladder_env")
    for (image,) in query("[I]", f"image({s}, I)"):
        add(image, "image")
    for (name,) in query("[N]", f"container_setting({s}, _, N)"):
        add(name, "container_setting")
    for (port,) in query("[P]", f"provides({s}, _, P, _)"):
        add(port, "provides")
    for key, value in query("[K, V]", f"value({s}, K, V)"):
        if key != "compose_version":                    # a fact about the guest, not a value to write
            add(value, f"value {key}")
    for (path,) in query("[P]", f"data_volume({s}, _, P, _, _)"):
        add(path, "data_volume")
    for n, text in query("[N, T]", f"step({s}, N, T)"):
        for pattern in (PATH, NAME, OWNERS):
            for found in pattern.findall(text):
                add(found, f"step {n}")
        for quoted in re.findall(r"`([^`]+)`", text):
            if "<" not in quoted and not SETTING.match(quoted + " "):
                add(quoted, f"step {n}")
        for setting in SETTING.findall(text) if "`" in text else []:
            if f"`{setting}:" in text:
                add(setting + ":", f"step {n}")
    return out


def file_rules(task: int) -> dict[str, dict]:
    """{path: {mode, owner, group, step}} from the step texts: `PATH (0600...)`, `(owner root, group g, mode 0640...)`, `owned by the X user and group`."""
    out: dict[str, dict] = {}
    for n, text in query("[N, T]", f"step({LEVELS[task]['service']}, N, T)"):
        base = next(iter(PATH.findall(text)), "")
        for path, mode in re.findall(r"((?:/|certs/)[\w./-]+) \((0[0-7]{3})", text):
            out[path if path.startswith("/") else f"{base}/{path}"] = {"mode": mode, "step": n}
        if m := re.search(r"\(owner (\S+), group (\S+), mode (0[0-7]{3})", text):
            out[base] = {"owner": m[1], "group": m[2], "mode": m[3], "step": n}
        if m := re.search(r"owned by the (\S+) user and group", text):
            out[base] = {"owner": m[1], "group": m[1], "step": n}
        if "all owned by root" in text:
            for rule in out.values():
                if rule["step"] == n:
                    rule["owner"] = "root"
    return out


# ---------------- what the draft says ----------------

def strings(value) -> list[str]:
    if isinstance(value, dict):
        return [x for k, v in value.items() for x in [str(k)] + strings(v)]
    if isinstance(value, list):                           # a command given as a list is also read as one line
        line = [" ".join(map(str, value))] if len(value) > 1 and all(isinstance(v, (str, int)) for v in value) else []
        return line + [x for v in value for x in strings(v)]
    return [] if value is None else [str(value)]


def resolve(text: str, names: dict) -> str:
    """Simple `{{ name }}` and `{{ item.key }}` references replaced by their text. Anything else in braces stays as it is."""
    for _ in range(6):
        new = re.sub(r"\{\{\s*([\w.]+)\s*\}\}", lambda m: names.get(m[1], m[0]), text)
        if new == text:
            break
        text = new
    return text


def inner_yaml(text: str) -> list[str]:
    """The values inside a text that is itself YAML (a compose file written by a task, or a template); nothing if it is not."""
    try:
        doc = yaml.safe_load(re.sub(r"\{\{.*?\}\}", "TEMPLATE", text))
    except yaml.YAMLError:
        return []
    return strings(doc) if isinstance(doc, (dict, list)) else []


def scalars(mapping) -> dict[str, str]:
    return {str(k): str(v) for k, v in (mapping or {}).items() if isinstance(v, (str, int)) and not isinstance(v, bool)} if isinstance(mapping, dict) else {}


def without_comments(body: str) -> str:
    return "\n".join(re.sub(r"(^|\s)#(?=\s|$|[^!]).*$", "", line) if not re.search(r"""["'].*#.*["']""", line) else line for line in body.splitlines())


def parsed(tree: Path) -> tuple[str, list[tuple[dict, dict]]]:
    """(all effective text, [(task, the names it sees, one entry per loop item)])."""
    names, tasks, texts = {}, [], []
    for path in sorted(p for p in Path(tree).rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".md"):
        body = path.read_text(errors="replace")
        docs = None
        if path.suffix in (".yml", ".yaml"):
            try:
                docs = [d for d in ansible_yaml.load_all(body) if d]
            except yaml.YAMLError:
                docs = None
        if docs is None:
            texts.append(without_comments(body))
            continue
        for doc in docs:
            texts += strings(doc)
            for play in doc if isinstance(doc, list) else [doc]:
                names.update(scalars(play.get("vars")) if isinstance(play, dict) else {})
            tasks += integrity.tasks_of(doc) if isinstance(doc, (list, dict)) else []
    for t in tasks:
        module, arg = integrity.module_of(t)
        if module and integrity.short(module) == "set_fact":
            names.update(scalars(arg))
    seen = []
    for t in tasks:
        local = {**names, **scalars(t.get("vars"))}
        items = t.get("loop", t.get("with_items"))
        for item in items if isinstance(items, list) and items else [None]:
            more = {f"item.{k}": v for k, v in scalars(item).items()} if isinstance(item, dict) else {"item": str(item)} if item is not None else {}
            seen.append((t, {**local, **more}))
            texts += [resolve(x, seen[-1][1]) for x in strings(t)] if more or t.get("vars") else []
    texts = [without_comments(resolve(x, names)) if "\n" in x else resolve(x, names) for x in texts]
    return "\n".join(texts + [y for x in texts if "\n" in x for y in inner_yaml(x)]), seen


def distance(a: str, b: str, limit: int = 2) -> int:
    """Edits (insert, delete, replace, swap of neighbours) between two words; more than `limit` is reported as limit + 1."""
    if abs(len(a) - len(b)) > limit:
        return limit + 1
    before, row = [], list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        before, last, row = row, before, [i]
        for j, y in enumerate(b, 1):
            cost = min(before[j] + 1, row[j - 1] + 1, before[j - 1] + (x != y))
            if i > 1 and j > 1 and x == b[j - 2] and a[i - 2] == y:
                cost = min(cost, last[j - 2] + 1)
            row.append(cost)
    return min(row[-1], limit + 1)


def damaged_copy(word: str, value: str) -> bool:
    if "…" in word or "..." in word:
        start, _, end = word.replace("...", "…").partition("…")
        return len(start) + len(end) >= 5 and value.startswith(start) and value.endswith(end) and len(value) > len(start) + len(end)
    return len(value) >= 8 and word != value and distance(word, value) <= 2


def octal(mode) -> str | None:
    if isinstance(mode, int):
        return f"{mode:04o}"                              # unquoted 0600 is read by YAML as an octal number
    return f"{int(mode, 8):04o}" if re.fullmatch(r"0?o?[0-7]{3,4}", str(mode)) else None


def compare(task: int, tree: Path) -> dict:
    want, (text, tasks) = specified(task), parsed(tree)
    words = {part.strip(".:-") for w in WORD.findall(text) for part in [w, *re.split(r"[/:]", w)]}         # a name inside an address counts too
    paths = {"/".join(v.split("/")[:n]) for v in want if v.startswith("/") for n in range(2, len(v.split("/")) + 1)}      # a specified file's folders
    known = set(want) | {v.strip(".:") for v in want} | paths | {part for v in want for part in re.split(r"[/:]", v)}
    exact = {v: bool(re.search(rf"(?<![\w-]){re.escape(v)}(?![\w-])", text)) for v in want}
    damaged = sorted({(w, v) for w in words - known for v in want if " " not in v and not v.isdigit() and damaged_copy(w, v.strip(":"))
                      and not any(w == k or w.startswith(k + "/") for k in want if k.startswith("/"))})
    different = []
    for t, names in tasks:
        _, arg = integrity.module_of(t)
        if not isinstance(arg, dict):
            continue
        path = resolve(str(arg.get("path") or arg.get("dest") or arg.get("name") or ""), names)
        if (rule := file_rules_cached(task).get(path)) is None:
            continue
        for key in ("mode", "owner", "group"):
            if key in arg and key in rule:
                raw = arg[key] if isinstance(arg[key], int) else resolve(str(arg[key]), names)
                got = octal(raw) if key == "mode" else str(raw)
                if got is not None and "{{" not in got and got != rule[key] and not (got == "0" and rule[key] == "root"):
                    different.append({"path": path, "what": key, "specified": rule[key], "draft": got, "task": t.get("name"), "source": f"step {rule['step']}"})
    return {"version": VERSION, "task": task, "specified": len(want), "exact": sum(exact.values()),
            "damaged": [{"draft": w, "specified": v, "source": want[v]} for w, v in damaged], "different": different,
            "not_seen": [{"specified": v, "source": want[v]} for v, ok in exact.items() if not ok]}


_rules: dict = {}


def file_rules_cached(task: int) -> dict:
    return _rules.setdefault(task, file_rules(task))


def main() -> int:
    args = [a for a in sys.argv[1:] if a != "--json"]
    if len(args) < 2:
        print(__doc__, file=sys.stderr)
        return 2
    found = {t: compare(int(args[0]), Path(t).resolve(strict=True)) for t in args[1:]}
    if "--json" in sys.argv:
        print(json.dumps(found, indent=1, ensure_ascii=False))
        return 0
    for t, r in found.items():
        print(f"{t}: {r['exact']} of {r['specified']} specified values seen exactly; damaged {len(r['damaged'])}, different {len(r['different'])}, not seen {len(r['not_seen'])}")
        for kind in ("damaged", "different", "not_seen"):
            for f in r[kind]:
                print(f"  {kind}: " + ", ".join(f"{k} {v!r}" for k, v in f.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
