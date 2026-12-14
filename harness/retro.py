"""Tables from rescored outputs: what each builder got wrong, what each review did about it, and what was checked.

python3 harness/retro.py <rescore.json> [--within framework-repair-2026-12-14]
Reads only. A "finding" is one line the checker printed; lines are compared without file paths, so a defect that only
moved to another file counts as retained.
"""
import argparse
import collections
import json
import re
from pathlib import Path

SHORT = {"qwen3.8-flash-next-q4-gufo": "Flash-Next", "qwen4-35b-a3b-q8-upstream": "Qwen4",
         "qwen4-35b-a3b-q8-upstream+invented": "Qwen4+names"}


def finding(line: str) -> str:
    line = re.sub(r"\s*\([^()]*\.(ya?ml|sh|j2|md|tf|hcl)[^()]*\)$", "", line)
    return re.sub(r"(?<![\w.-])(?:[\w.+-]+/)+[\w.+-]+\.(ya?ml|sh|j2|md|tf|hcl):?(\d+:)*\s*", "", line)


def findings(row: dict) -> set:
    return {(name, finding(line)) for name, check in row["checks"].items() for line in check["found"]}


def table(heads: list, rows: list) -> str:
    cells = lambda row: "| " + " | ".join(str(c) for c in row) + " |"
    return "\n".join([cells(heads), cells(["---"] * len(heads))] + [cells(r) for r in rows]) + "\n"


def parts(row: dict, root: str):
    """(reviewer or '', builder, draft name) from a paired-experiment path."""
    bits = row["run"].split(root + "/", 1)[1].split("/")
    return (SHORT.get(bits[1], bits[1]), SHORT.get(bits[2], bits[2]), bits[3]) if bits[0] == "repairs" \
        else ("", SHORT.get(bits[1], bits[1]), bits[2])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("rescored", type=Path)
    parser.add_argument("--within", default="framework-repair-2026-12-14")
    args = parser.parse_args()
    every = json.loads(args.rescored.read_text())
    paired = [r for r in every if f"/{args.within}/" in r["run"]]
    drafts, repairs = {}, []
    for row in paired:
        reviewer, builder, name = parts(row, args.within)
        if reviewer:
            repairs.append((reviewer, builder, name, row))
        else:
            drafts[(builder, name)] = row

    print("## Findings in first drafts, by check\n")
    builders = sorted({b for b, _ in drafts})
    count = collections.Counter((name, b) for (b, _), row in drafts.items() for name, _ in findings(row))
    names = sorted({n for n, _ in count}, key=lambda n: -sum(count[n, b] for b in builders))
    print(table(["check"] + builders, [[n] + [count[n, b] for b in builders] for n in names]
                + [["total"] + [sum(count[n, b] for n in names) for b in builders]]))

    print("## Drafts with at least one finding, by check (one cause printed many times counts once)\n")
    hit = collections.Counter((name, b) for (b, _), row in drafts.items() for name in {n for n, _ in findings(row)})
    of = collections.Counter(b for b, _ in drafts)
    print(table(["check"] + [f"{b} (of {of[b]})" for b in builders], [[n] + [hit[n, b] for b in builders] for n in names]
                + [["any check"] + [sum(bool(findings(row)) for (x, _), row in drafts.items() if x == b) for b in builders]]))

    print("## Each review: findings resolved, retained, introduced\n")
    totals, rows = collections.defaultdict(lambda: [0, 0, 0, 0]), []
    detail = []
    for reviewer, builder, name, row in sorted(repairs, key=lambda r: r[:3]):
        before, after = findings(drafts[builder, name]), findings(row)
        counts = [len(before), len(before - after), len(before & after), len(after - before)]
        rows.append([reviewer, builder, name] + counts)
        totals[reviewer, builder] = [a + b for a, b in zip(totals[reviewer, builder], counts)]
        detail += [(reviewer, builder, name, n, line) for n, line in sorted(after - before)]
    heads = ["reviewer", "builder", "draft", "before", "resolved", "retained", "introduced"]
    print(table(heads, rows))
    print("### Totals\n")
    print(table(heads[:2] + heads[3:], [list(k) + v for k, v in sorted(totals.items())]))
    print("### Introduced by a review\n")
    print(table(["reviewer", "builder", "draft", "check", "finding"], detail) if detail else "none\n")

    print("## What could be judged, over these outputs\n")
    status = collections.Counter((check["level"], name, check["status"])
                                 for row in paired for name, check in row["checks"].items())
    keys = sorted({(level, name) for level, name, _ in status})
    kinds = ["passed", "failed", "untested", "inapplicable"]
    print(table(["level", "check"] + kinds, [[l, n] + [status[l, n, k] for k in kinds] for l, n in keys]))

    print("## All retained outputs outside the paired experiment, last state of each run\n")
    last = {}
    for row in every:
        if f"/{args.within}/" in row["run"] or re.search(r"/(discarded|invalid)[^/]*/", row["run"]):
            continue
        last[row["run"]] = row
    groups = collections.defaultdict(list)
    for run, row in last.items():
        found = re.search(r"homelab-model-tests/(?:runs|night|guard2)/(.+?)/task-\d+", run)
        groups[found.group(1) if found else run.split("homelab-model-tests/")[1].split("/")[0]].append(row)
    out = []
    for group, members in sorted(groups.items()):
        number = [len(findings(r)) for r in members]
        worst = collections.Counter(n for r in members for n, _ in findings(r)).most_common(3)
        out.append([group, len(members), sum(1 for n in number if not n), sum(number),
                    ", ".join(f"{n} {c}" for n, c in worst)])
    print(table(["run group", "outputs", "with no finding", "findings", "most frequent"], out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
