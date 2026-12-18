#!/usr/bin/env python3
"""List the Ansible uri tasks of a candidate that accept an HTTP error status (4xx) as success.

scan_error_acceptance.py TREE [TREE ...] [--json OUT]

A task such as `status_code: [201, 400]` lets a rejected request pass. That is sometimes meant ("already exists"), but it
also hides an invalid request: in G4 four required objects were never created and both passes still reported rc 0.
The scan cannot judge intent. It reports each task with what a reviewer needs: the method, the url, the accepted codes,
whether the response is registered, whether failed_when is used, and whether a later GET of the same collection exists in the
same file (a candidate for the independent verification of the resulting state). The rule it supports:
  an expected error must be named (the one code, with a reason), and the state it leaves must be verified independently.
Classification of each finding (candidate defect / expected duplicate handled / environment / timing / evaluator) is a human
step recorded beside the report; this tool does not decide it.
"""
import json
import re
import sys
from pathlib import Path

import yaml


def tasks(node):
    """Every dict that looks like a task (has a module key), at any depth, in file order."""
    if isinstance(node, dict):
        if any(k in node for k in ("ansible.builtin.uri", "uri")):
            yield node
        for v in node.values():
            yield from tasks(v)
    elif isinstance(node, list):
        for v in node:
            yield from tasks(v)


def collection(url: str) -> str:
    path = re.sub(r"^.*?/api/v3", "", str(url)).split("?")[0]
    return "/".join(p for p in path.strip("/").split("/") if not re.fullmatch(r"[0-9a-f-]{8,}|\d+|\{\{.*", p)) or "?"


def scan(tree: Path) -> list[dict]:
    findings = []
    for f in sorted(list(tree.rglob("*.yml")) + list(tree.rglob("*.yaml"))):
        try:
            docs = list(yaml.safe_load_all(f.read_text()))
        except yaml.YAMLError:
            continue
        found = list(tasks(docs))
        for i, t in enumerate(found):
            module = t.get("ansible.builtin.uri") or t.get("uri") or {}
            codes = module.get("status_code", 200)
            codes = codes if isinstance(codes, list) else [codes]
            errors = [c for c in codes if str(c).isdigit() and int(c) >= 400]
            if not errors:
                continue
            coll = collection(module.get("url", ""))
            later = [x for x in found[i + 1:] if (x.get("ansible.builtin.uri") or x.get("uri") or {}).get("method", "GET") == "GET"
                     and collection((x.get("ansible.builtin.uri") or x.get("uri") or {}).get("url", "")) == coll]
            findings.append({"file": str(f.relative_to(tree)), "task": t.get("name"), "method": module.get("method", "GET"), "collection": coll,
                             "accepted_codes": codes, "error_codes_accepted": errors, "registered": "register" in t,
                             "failed_when": "failed_when" in t, "later_get_of_same_collection": bool(later)})
    return findings


def main() -> int:
    args = [a for a in sys.argv[1:]]
    out = None
    if "--json" in args:
        i = args.index("--json"); out = Path(args[i + 1]); del args[i:i + 2]
    report = {}
    for tree in map(Path, args):
        report[str(tree)] = scan(tree)
        rows = report[str(tree)]
        print(f"{tree}: {len(rows)} tasks accept an error status; "
              f"{sum(not r['later_get_of_same_collection'] for r in rows)} have no later GET of the same collection")
    if out:
        out.write_text(json.dumps(report, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
