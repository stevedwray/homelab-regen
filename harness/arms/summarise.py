#!/usr/bin/env python3
"""Summarise the documentation experiment: one row per draft, one row per arm, all drafts rescored the same way.

python3 harness/arms/summarise.py <runs folder with results-A|B|C> <baseline results folder> <schema.yml> <out.json>

Every draft, baseline included, is run through today's check.py and apidocs.py, so the arms are compared with one
checker. Reads the harness's own result.json and docs-calls.jsonl; changes nothing in them.
"""
import glob
import json
import statistics as st
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
import apiscan  # noqa: E402
import apidocs  # noqa: E402
OPERATIONS = REPO / "reference" / "authentik-task-09-operations.json"


def drafts(runs: Path, baseline: Path) -> dict[str, Path]:
    found = {}
    for arm in "ABCDEFG":
        for n in range(1, 7):
            if hit := glob.glob(f"{runs}/results-{arm}/drafts/*/task-09-r{n}"):
                found[f"{arm}{n}"] = Path(hit[0])
    for n in range(1, 7):
        if hit := glob.glob(f"{baseline}/drafts/*/task-09-r{n}"):
            found[f"Z{n}"] = Path(hit[0])
    return found


def checks(output: Path) -> dict:
    run = subprocess.run([sys.executable, str(REPO / "check.py"), str(output), "9"], capture_output=True, text=True)
    lines = run.stdout.splitlines()
    failed = [l.split(": ")[0][6:] for l in lines if l.startswith("CHECK ") and l.endswith(": failed")]
    return {"fail": [l[5:] for l in lines if l.startswith("FAIL ")], "failed_checks": failed}


def docs(path: Path) -> dict:
    log = path / "docs-calls.jsonl"
    rows = [json.loads(l) for l in log.read_text().splitlines()] if log.exists() else []
    search = [r for r in rows if r.get("tool") == "search_vendor_docs"]
    queries = [r["arguments"].get("query") for r in search]
    return {"calls": len(rows), "searches": len(search), "documents": sum(r.get("tool") == "get_document" for r in rows),
            "tokens": sum(r.get("tokens_estimate") or 0 for r in rows),
            "empty": sum(1 for r in search if not r.get("hits")), "repeated": len(queries) - len(set(queries)),
            "errors": sum(1 for r in rows if r.get("error") or r.get("failed") or r.get("refused")),
            "seconds": round(sum(r.get("seconds") or 0 for r in rows), 1)}


def mentioned(output: Path) -> int:
    """Required operations whose route appears anywhere in the draft's text. An upper bound, not a score: it ignores the
    method and the body, but it does see calls that a script assembles at run time, which apidocs.py cannot read."""
    import re
    text = "\n".join(p.read_text(errors="replace") for p in output.rglob("*") if p.is_file() and p.suffix in
                     (".yml", ".yaml", ".py", ".sh", ".j2", ".md", ".hcl", ".json"))
    found = 0
    for operation in json.loads(OPERATIONS.read_text()):
        patterns = {c.split()[1] for c in operation["calls"]}
        found += any(re.search(re.escape(p.strip("/")).replace(r"\{\}", r"[^/\s'\"]+"), text) for p in patterns)
    return found


def row(path: Path, schema: Path) -> dict:
    output = path / "output-1"
    score = json.loads(subprocess.run([sys.executable, str(REPO / "apidocs.py"), "score", str(schema), str(OPERATIONS), str(output)],
                                      capture_output=True, text=True, check=True).stdout)[str(output)]
    new = apiscan.score(apidocs.load(schema), json.loads(OPERATIONS.read_text()), output)
    result = json.loads((path / "result.json").read_text())
    first = result["rounds"][0]
    return {"calls": score["calls"], "wrong_calls": score["wrong_calls"], "no_such_path": score["no_such_path"],
            "wrong_method": score["wrong_method"], "required": score["required"], "correct": len(score["correct"]),
            "attempted_wrongly": len(score["attempted_wrongly"]), "omitted": len(score["omitted"]),
            "bodies_not_read": score["bodies_not_read"], "scripts_not_read": score["scripts_not_read"], "mentioned": mentioned(output),
            "v2": {k: (len(v) if isinstance(v, list) and k != "wrong" else v) for k, v in new.items()} | {"wrong_detail": new["wrong"]},
            "minutes": round(first["seconds"] / 60, 1), "requests": first["requests"], "status": result["status"],
            "guard_blocked": result["blocked_calls"], "guard_ended": result["ended_turns"],
            "files": len(list(output.rglob("*"))) if output.exists() else 0, **checks(output), "docs": docs(path)}


def main() -> int:
    runs, baseline, schema, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4])
    rows = {name: row(path, schema) for name, path in drafts(runs, baseline).items()}
    out.write_text(json.dumps(rows, indent=1))
    names = {"Z": "baseline", "A": "A", "B": "B", "C": "C", "D": "D", "E": "E", "F": "F", "G": "G"}
    print("v1 = apidocs.py as first run; v2 = apiscan.py (scripts, blueprints, unevaluable shown separately)")
    print(f"{'arm':8} {'n':>2} | {'v1 ops':>6} {'v1 inv%':>7} | {'v2 ok':>5} {'wrong':>5} {'uneval':>6} {'omit':>5} {'calls':>5} {'inv%':>5} |"
          f" {'static':>6} {'srch':>5} {'tok':>6} {'min':>5}")
    for arm, label in names.items():
        r = [v for k, v in rows.items() if k[0] == arm]
        if not r:
            continue
        v1c, v1w = sum(x["calls"] for x in r), sum(x["wrong_calls"] for x in r)
        j, w = sum(x["v2"]["judged"] for x in r), sum(x["v2"]["wrong_calls"] for x in r)
        print(f"{label:8} {len(r):>2} | {st.mean(x['correct'] for x in r):6.1f} {100 * v1w / max(v1c, 1):7.1f} |"
              f" {st.mean(x['v2']['correct'] for x in r):5.1f} {st.mean(x['v2']['incorrect'] for x in r):5.1f}"
              f" {st.mean(x['v2']['unevaluable'] for x in r):6.1f} {st.mean(x['v2']['omitted'] for x in r):5.1f} {j:5} {100 * w / max(j, 1):5.1f} |"
              f" {sum(bool(x['failed_checks']) for x in r):6} {st.mean(x['docs']['searches'] for x in r):5.1f}"
              f" {st.mean(x['docs']['tokens'] for x in r):6.0f} {st.mean(x['minutes'] for x in r):5.1f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
