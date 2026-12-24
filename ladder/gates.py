#!/usr/bin/env python3
"""Gates 1 and 2 of a ladder level: the reference passes everything on both passes, and every seeded-defect control fails what it names.

python3 -m ladder.gates run <level> --approved      runs the reference and every control in the guest (needs the operator's approval)
python3 -m ladder.gates judge <level> <runs folder> reads runs already done and says which gate holds; no guest

A control that is not caught means its test is too weak to trust: the level is not admitted until the test is corrected (for every
candidate, and recorded). A reference that fails means the spec, the environment or the test is wrong, not a model.
"""
import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from ladder import controls  # noqa: E402
from ladder.levels import EXTRA_STAGES, repeats_quiet  # noqa: E402

RUNS = Path.home() / "homelab-model-tests/validation/runs"
TASK = {1: 31, 2: 32, 3: 33}


def stage_results(result: dict, level: int) -> dict:
    """Every test result of a run, keyed 'stage/test'."""
    out = {}
    for stage in ("acceptance1", "acceptance2", "acceptance_restart", "acceptance3", "acceptance_final"):
        for n, r in (result.get(stage) or {}).items():
            out[f"{stage}/{n}"] = r["result"]
    return out


def failing_names(result: dict) -> set:
    return {k.split("/", 1)[1] for k, v in stage_results(result, 0).items() if v != "pass"}


def judge_reference(result: dict, level: int) -> dict:
    all_pass = all(v == "pass" for v in stage_results(result, level).values())
    state_quiet, told_quiet = repeats_quiet(result)
    return {"holds": bool(result.get("pass1", {}).get("rc") == 0 and result.get("pass2", {}).get("rc") == 0 and all(s in result for s in EXTRA_STAGES[level]) and all_pass
                          and result.get("state_difference") == {} and state_quiet and told_quiet
                          and (result["pass2"]["recap"][0]["changed"] == 0 if result.get("pass2", {}).get("recap") else False)),
            "failing": sorted(k for k, v in stage_results(result, level).items() if v != "pass"),
            "state_difference": result.get("state_difference"), "changed_pass2": (result.get("pass2", {}).get("recap") or [{}])[0].get("changed")}


def judge_control(result: dict, control: dict) -> dict:
    failing = failing_names(result)
    named = set(control["fails"])
    allowed = named | set(control.get("consequential", []))
    unrelated = sorted(failing - allowed)          # a failure no one asked for would mask what the control is meant to show
    caught = named <= failing
    repeat_defect = bool(control.get("also_not_idempotent"))
    p2 = (result.get("pass2", {}).get("recap") or [{}])[0].get("changed")
    seen_repeat = bool(result.get("state_difference")) or bool(p2) or bool(result.get("state_difference4"))
    return {"name": control["name"], "caught": caught if named else True, "named": sorted(named), "failing": sorted(failing),
            "unrelated_failures": unrelated, "repeat_defect_seen": seen_repeat if repeat_defect else None,
            "holds": (caught if named else True) and not unrelated and (seen_repeat if repeat_defect else True)
            and (judge_reference(result, result["level"])["holds"] if control.get("must_pass") else True)}


def judge(level: int, runs: Path) -> dict:
    ref = json.loads((runs / f"gate-l{level}-reference" / "result.json").read_text())
    report = {"level": level, "reference": judge_reference(ref, level), "controls": []}
    for c in controls.CONTROLS[level]:
        f = runs / f"gate-l{level}-{c['name']}" / "result.json"
        report["controls"].append(judge_control(json.loads(f.read_text()), c) if f.is_file() else {"name": c["name"], "holds": False, "missing": True})
    report["admitted"] = report["reference"]["holds"] and all(c["holds"] for c in report["controls"])
    return report


def run(level: int) -> None:
    task = TASK[level]
    with tempfile.TemporaryDirectory() as tmp:
        jobs = [("reference", controls.REFERENCE[level])] + [(c["name"], controls.build(level, c["name"], Path(tmp) / c["name"])) for c in controls.CONTROLS[level]]
        for name, tree in jobs:
            rid = f"gate-l{level}-{name}"
            print("running", rid, flush=True)
            subprocess.run([sys.executable, str(HERE.parent / "validation/run_candidate.py"), "--approved", "--accommodate", "--task", str(task),
                            "--tree", str(tree), "--id", rid], check=False, timeout=3600)


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["run", "judge"])
    p.add_argument("level", type=int, choices=[1, 2, 3])
    p.add_argument("runs", nargs="?", type=Path, default=RUNS)
    p.add_argument("--approved", action="store_true")
    a = p.parse_args()
    if a.mode == "run":
        if not a.approved:
            sys.exit("needs --approved: this runs the reference and every control in the validation guest")
        run(a.level)
        return 0
    report = judge(a.level, a.runs)
    print(json.dumps(report, indent=1))
    return 0 if report["admitted"] else 1


if __name__ == "__main__":
    sys.exit(main())
