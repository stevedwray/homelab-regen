"""Apply the extra checks to runs already on disk and write <results>/rescore.md. Changes no run.

Old runs kept only the output after the fix round, so these findings are about the final files, not the first attempt.

python3 harness/rescore.py --target <target repository>
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]

import extra_checks  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--results", type=Path, default=Path("~/homelab-model-tests"))
    parser.add_argument("--target", type=Path)
    args = parser.parse_args()
    results = args.results.expanduser().resolve()
    target = args.target.expanduser() if args.target else None
    rows = ["| Model | Tool | Task | Run | Status | FAIL first | FAIL final | Misplaced | Invented env | Syntax |",
            "|---|---|---|---|---|---|---|---|---|---|"]
    detail = []
    for path in sorted(results.glob("runs/*/*/*/r[0-9]/result.json")):
        r = json.loads(path.read_text())
        run = path.parent
        output = run / "ws" / "output" / f"task-{r['task']:02d}"
        packet = run / "ws" / "PACKET.md"
        if not output.is_dir() or not packet.is_file() or not r["rounds"]:
            continue
        found = extra_checks.run_all(output, packet.read_text(), target)
        model = r["model"] + (f" [{r['profile']}]" if r.get("profile") else "")
        rows.append(f"| {model} | {r['tool']} | {r['task']} | {run.name} | {r['status']} | {len(r['rounds'][0]['fail'])} | "
                    f"{len(r['rounds'][-1]['fail'])} | {len(found['misplaced'])} | {len(found['invented_env'])} | "
                    f"{'-' if found['syntax'] is None else len(found['syntax'])} |")
        lines = found["misplaced"] + found["invented_env"] + (found["syntax"] or [])
        if lines:
            detail += [f"\n### {model} {r['tool']} task {r['task']} {run.name}", ""] + [f"- {x}" for x in lines]
    (results / "rescore.md").write_text("\n".join(rows + detail) + "\n")
    print(f"{len(rows) - 2} runs -> {results / 'rescore.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
