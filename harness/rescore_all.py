"""Run the current checker over every retained output under the results folders and compare with what was recorded.

python3 harness/rescore_all.py --results <folder> [<folder>...] [--target <repo>] [--out <file.json>]
Reads only; recorded results are never changed.
"""
import argparse
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO), str(REPO / "harness")]
import ansible_scan  # noqa: E402
import check  # noqa: E402


def outputs(folder: Path):
    """(run directory, task, stage, output folder) for every output a run kept."""
    for result in sorted(folder.rglob("result.json")):
        run_dir, data = result.parent, json.loads(result.read_text())
        task = data.get("task") or int(re.search(r"task-(\d+)", str(run_dir)).group(1))
        final = run_dir / f"ws/output/task-{task:02d}"
        if "reviewer" in data:
            yield run_dir, task, "repair", final, data.get("after")
            continue
        rounds = data.get("rounds") or []
        kept = sorted(run_dir.glob("output-*"))
        for number, folder_ in enumerate(kept, 1):
            yield run_dir, task, f"round {number}", folder_, rounds[number - 1]["fail"] if number <= len(rounds) else None
        if not kept and final.is_dir():
            yield run_dir, task, "final", final, rounds[-1]["fail"] if rounds else None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--results", type=Path, nargs="+", required=True)
    parser.add_argument("--target", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    rows, errors = [], []
    for folder in args.results:
        for run_dir, task, stage, output, recorded in outputs(folder.expanduser().resolve()):
            if not output.is_dir():
                continue
            try:
                report, _ = check.assess(output, str(task), args.target.expanduser().resolve() if args.target else None)
                report.add("L1", "misplaced keywords", ansible_scan.scan(output))
            except Exception as error:                     # one odd output must not hide the rest
                errors.append(f"{run_dir} {stage}: {type(error).__name__}: {error}"[:300])
                continue
            rows.append({"run": str(run_dir), "task": task, "stage": stage, "recorded": recorded,
                         "checks": report.checks})
    args.out.write_text(json.dumps(rows, indent=1))
    print(f"{len(rows)} outputs rescored, {len(errors)} errors")
    print("\n".join(errors[:10]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
