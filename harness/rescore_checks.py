"""Score the final files of runs on disk with two versions of check.py, side by side. Changes no run.

python3 harness/rescore_checks.py --old <checkout with the earlier check.py> --out <report.md>

Only the files left after a run's last round were kept, so this is about final output, not the first attempt.
"""
import argparse
import json
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent


def fails(checkout: Path, output: Path, task: int) -> list[str]:
    run = subprocess.run([sys.executable, str(checkout / "check.py"), str(output), str(task)],
                         capture_output=True, text=True, timeout=600)
    if run.returncode not in (0, 1):
        raise RuntimeError(f"{checkout}/check.py on {output}: {run.stderr.strip()[-300:]}")
    return [line[5:] for line in run.stdout.splitlines() if line.startswith("FAIL ")]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--old", type=Path, required=True)
    parser.add_argument("--results", type=Path, default=Path("~/homelab-model-tests"))
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    results = args.results.expanduser().resolve()
    rows, groups = [], defaultdict(list)
    for root in ("runs", "guard2/runs", "night/runs"):
        for path in sorted(results.glob(f"{root}/*/*/*/r[0-9]/result.json")):
            r = json.loads(path.read_text())
            output = path.parent / "ws" / "output" / f"task-{r['task']:02d}"
            if not output.is_dir() or not r["rounds"]:
                continue
            old = fails(args.old.expanduser().resolve(), output, r["task"])
            new = fails(HERE, output, r["task"])
            name = f"{root.split('/')[0]} | {path.parts[-5]} | {r['tool']}"
            entry = (r["task"], path.parent.name, len(r["rounds"][-1]["fail"]), len(old), len(new))
            groups[name].append(entry)
            rows.append(f"| {name} | {entry[0]} | {entry[1]} | {entry[2]} | {entry[3]} | {entry[4]} |")
    out = ["# Final files, old and new checker", "",
           "| Results | Model and profile | Tool | Tasks | Runs | No FAIL, old | No FAIL, new | FAILs, old | FAILs, new |",
           "|---|---|---|---|---|---|---|---|---|"]
    for name, entries in groups.items():
        for label, chosen in (("all", entries), ("3 5 9 13", [e for e in entries if e[0] in (3, 5, 9, 13)])):
            if chosen:
                out.append(f"| {name} | {label} | {len(chosen)} | {sum(e[3] == 0 for e in chosen)} | "
                           f"{sum(e[4] == 0 for e in chosen)} | {sum(e[3] for e in chosen)} | {sum(e[4] for e in chosen)} |")
    out += ["", "## Every run", "",
            "| Results | Model and profile | Tool | Task | Run | Recorded at the time | Old checker now | New checker |",
            "|---|---|---|---|---|---|---|---|"] + rows
    args.out.expanduser().write_text("\n".join(out) + "\n")
    print("\n".join(line for line in out[:out.index("## Every run")]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
