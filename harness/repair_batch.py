#!/usr/bin/env python3
"""Autonomous repair of several unsuccessful drafts in one approved run: the Framework's model server is brought up once, each candidate gets its
own loop (harness/autorepair.py: execute in the guest, diagnose, repair, up to the budget), and one report is kept.

    repair_batch.py --manifest FILE --results DIR --remote-ssh 'CMD' --model ID --approved [--budget 5] [--only NAME ...]

The manifest is a JSON list of {"name": "L2-r4", "task": 32, "candidate": "/abs/path/to/the/draft/tree"}. The originals are only read.
Success is the ladder's own definition (autorepair.outcome "clean") AND the integrity guard (integrity.py); no accommodation is applied unless
--accommodate is given. The report counts, for n repairs, the candidates that succeeded with at most n repairs (cumulative), and keeps regressions,
rounds, and inference time apart from guest execution time.

A run that fails for an infrastructure reason stops, records why, and always restores the Framework's previous model.
"""
import argparse
import json
import shlex
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import autorepair  # noqa: E402

REPORT_AT = (0, 1, 2, 3, 4, 5)


def run_batch(manifest: list[dict], results: Path, budget: int, executor_for, repairer_for, only: list[str] | None = None) -> dict:
    results.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    summaries, error = {}, None
    for item in manifest:
        if only and item["name"] not in only:
            continue
        try:
            summaries[item["name"]] = {**autorepair.loop(Path(item["candidate"]).resolve(strict=True), item["name"], results, budget,
                                                         executor_for(item), repairer_for(item), item["task"], strict=True), "task": item["task"]}
        except Exception as e:      # noqa: BLE001 - an infrastructure failure stops the run, with the reason recorded
            error = f"{item['name']}: {type(e).__name__}: {str(e)[:400]}"
            break
        (results / "report.json").write_text(json.dumps(report(summaries, budget, error, time.monotonic() - started), indent=1))
    rep = report(summaries, budget, error, time.monotonic() - started)
    (results / "report.json").write_text(json.dumps(rep, indent=1))
    (results / "report.md").write_text(render(rep))
    return rep


def rejudge(manifest: list[dict], results: Path, budget: int = 5) -> dict:
    """Recompute every candidate's verdicts from the saved round records and trees with the CURRENT integrity guard, without running anything.
    The original round.json, summary.json and report files are not touched; the result is written to report-rejudged-guard<version>.{json,md}. Each round keeps
    both verdicts (the guard version that ran, and this one), so a changed rule can be audited."""
    import integrity
    summaries = {}
    for item in manifest:
        base = results / item["name"]
        files = sorted(base.glob("round-*/round.json"))
        if not files:
            continue
        rounds = [json.loads(f.read_text()) for f in files]
        for r in rounds:
            now = integrity.check(item["task"], base / "start", Path(r["tree_in"]))
            r["integrity_original"] = r.get("integrity")
            r["integrity"] = {"ok": now["ok"], "violations": now["violations"], "notes": now["notes"], "guard_version": now["guard_version"]}
            r["success"] = bool(r["outcome"]["clean"] and now["ok"])
        first = next((r["repairs_applied"] for r in rounds if r["success"]), None)
        success = first is not None
        last = rounds[-1]
        summaries[item["name"]] = {
            "task": item["task"], "candidate": item["name"], "success": success, "rounds": len(rounds), "repairs_to_success": first,
            "cumulative_success": {str(n): first is not None and first <= n for n in range(0, budget + 1)},
            "repair_seconds": [r["repair_s"] for r in rounds if r.get("repair_s") is not None],
            "inference_s": sum(r.get("repair_s", 0) for r in rounds), "execution_s": sum(r.get("execution_s", 0) for r in rounds),
            "regressions": [{"round": r["round"], "broken": r.get("previously_passing_now_broken", []), "worse": r.get("worse_than_previous", False)}
                            for r in rounds if r.get("previously_passing_now_broken") or r.get("worse_than_previous")],
            "stopped": None if success else last.get("stopped"),
            "integrity_violations": [{"round": r["round"], "violations": r["integrity"]["violations"]} for r in rounds if not r["integrity"]["ok"]],
            "integrity_changed_by_rejudging": [r["round"] for r in rounds if r["integrity_original"] is not None and r["integrity_original"]["ok"] != r["integrity"]["ok"]],
            "final": last["outcome"]}
    rep = report(summaries, budget, None, 0)
    rep["guard_version"] = integrity.GUARD_VERSION
    rep["integrity_changed_by_rejudging"] = {k: v["integrity_changed_by_rejudging"] for k, v in summaries.items() if v["integrity_changed_by_rejudging"]}
    name = f"report-rejudged-guard{integrity.GUARD_VERSION}"      # an earlier guard's verdicts stay as they were
    (results / f"{name}.json").write_text(json.dumps(rep, indent=1))
    (results / f"{name}.md").write_text(render(rep))
    return rep


def cost_by_repair(summaries: dict, budget: int) -> dict:
    """For each repair number: the inference spent on it over all candidates, the candidates that became a success with it, and seconds per success."""
    out = {}
    for n in range(1, budget + 1):
        spent = sum(v["repair_seconds"][n - 1] for v in summaries.values() if len(v["repair_seconds"]) >= n)
        won = sum(1 for v in summaries.values() if v["repairs_to_success"] == n)
        out[str(n)] = {"inference_s": spent, "additional_successes": won, "s_per_success": round(spent / won) if won else None}
    return out


def report(summaries: dict, budget: int, error: str | None, wall_s: float) -> dict:
    def cumulative(names):
        return {str(n): sum(1 for k in names if summaries[k]["cumulative_success"].get(str(n))) for n in REPORT_AT if n <= budget}
    levels = {n: [k for k, v in summaries.items() if v["task"] == 30 + n] for n in (1, 2, 3)}
    return {"candidates": len(summaries), "budget": budget, "error": error, "wall_s": round(wall_s),
            "inference_s": sum(v["inference_s"] for v in summaries.values()), "execution_s": sum(v["execution_s"] for v in summaries.values()),
            "cost_by_repair": cost_by_repair(summaries, budget),
            "succeeded": sorted(k for k, v in summaries.items() if v["success"]),
            "failed": sorted(k for k, v in summaries.items() if not v["success"]),
            "cumulative_success": {"all": cumulative(list(summaries)), **{f"level {lv}": cumulative(names) for lv, names in levels.items() if names}},
            "of": {"all": len(summaries), **{f"level {lv}": len(names) for lv, names in levels.items() if names}},
            "per_candidate": {k: {"task": v["task"], "success": v["success"], "repairs_to_success": v["repairs_to_success"], "rounds_run": v["rounds"],
                                  "stopped": v["stopped"], "regressions": v["regressions"], "integrity_violations": v["integrity_violations"],
                                  "inference_s": v["inference_s"], "execution_s": v["execution_s"], "final": v["final"]} for k, v in summaries.items()}}


def render(rep: dict) -> str:
    out = ["# Repair run report", "", f"Candidates: {rep['candidates']}, budget {rep['budget']} repairs each. Wall time {rep['wall_s']} s; inference (model step, including transfer) {rep['inference_s']} s; guest execution {rep['execution_s']} s."]
    if rep["error"]:
        out += ["", f"**The run stopped on an error:** {rep['error']}"]
    out += ["", "## Cumulative success after n repair rounds", "", "| Set | " + " | ".join(f"after {n}" for n in REPORT_AT if str(n) in rep["cumulative_success"]["all"]) + " | of |", "|---|" + "---|" * (len(rep["cumulative_success"]["all"]) + 1)]
    for k, v in rep["cumulative_success"].items():
        out.append(f"| {k} | " + " | ".join(str(x) for x in v.values()) + f" | {rep['of'][k]} |")
    out += ["", "## What each repair cost", "", "| Repair | Inference s | Additional successes | Inference s per success |", "|---|---|---|---|"]
    out += [f"| {n} | {c['inference_s']} | {c['additional_successes']} | {c['s_per_success'] if c['s_per_success'] is not None else 'none'} |" for n, c in rep["cost_by_repair"].items()]
    out += ["", "## Per candidate", "", "| Candidate | Success | Repairs to success | Rounds run | Regressions | Integrity violations | Inference s | Stopped |", "|---|---|---|---|---|---|---|---|"]
    for k, v in rep["per_candidate"].items():
        out.append(f"| {k} | {v['success']} | {v['repairs_to_success']} | {v['rounds_run']} | {len(v['regressions'])} | {len(v['integrity_violations'])} | {v['inference_s']} | {v['stopped'] or ''} |")
    return "\n".join(out) + "\n"


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--manifest", type=Path, required=True)
    p.add_argument("--results", type=Path, required=True)
    p.add_argument("--rejudge", action="store_true", help="recompute verdicts from the saved rounds with the current guard; runs nothing, needs no approval or ssh")
    p.add_argument("--remote-ssh", help="the ssh command prefix that reaches the Framework (with its approval), e.g. '/path/with-secrets-prod-framework ssh framework'")
    p.add_argument("--remote-base", default="/home/steve/homelab-model-tests/framework/repair-2026-12-24")
    p.add_argument("--model")
    p.add_argument("--profile", default="flash-nothink-gufo")
    p.add_argument("--budget", type=int, default=5)
    p.add_argument("--limit", type=int, default=3600, help="seconds per repair session")
    p.add_argument("--only", nargs="*", help="run only these candidate names")
    p.add_argument("--accommodate", action="store_true", help="off unless given; first-attempt scoring used none")
    p.add_argument("--approved", action="store_true", help="the operator has approved guest execution and the GPU model for this run")
    a = p.parse_args()
    if a.rejudge:
        print(render(rejudge(json.loads(a.manifest.read_text()), a.results.resolve(), a.budget)))
        return 0
    if not a.remote_ssh or not a.model:
        sys.exit("--remote-ssh and --model are required unless --rejudge")
    if not a.approved:
        sys.exit("needs --approved: the operator approves guest execution and the GPU model first")
    import remote
    manifest = json.loads(a.manifest.read_text())
    ssh = shlex.split(a.remote_ssh)
    executor_for = lambda item: (lambda tree, rid: autorepair.real_executor(tree, rid, item["task"], a.accommodate))  # noqa: E731
    repairer_for = lambda item: remote.make_remote_repairer(ssh, a.remote_base, item["task"], a.model, a.profile, a.limit)  # noqa: E731
    with remote.RemoteSession(ssh):
        rep = run_batch(manifest, a.results.resolve(), a.budget, executor_for, repairer_for, a.only)
    print(render(rep))
    return 1 if rep["error"] else 0


if __name__ == "__main__":
    sys.exit(main())
