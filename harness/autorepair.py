#!/usr/bin/env python3
"""Autonomous behavioural repair of one candidate: execute in the validation guest, diagnose, let the model repair, repeat.

    autorepair.py --candidate DIR --name D2 --results OUT --model ID --server URL --approved [--budget 5] [--instruction FILE]

Round k (1..budget+1): the current tree is executed twice in the clean guest (validation/run_candidate.py, with the runner's
environment accommodations applied to the run's copy); the evidence is turned into diagnostics (validation/feedback.py);
unless the candidate has succeeded, or this was the final execution, the model repairs the tree in a fresh Claude Code session
with the packet, the current files, the diagnostics and a harness-written history. Nothing the model could not be shown is
placed in its workspace. Every round keeps its input tree, its output tree, the diagnostics, the diff and the metrics under
OUT/NAME/round-NN. The original candidate is never written. The best tree seen is kept beside the final one.

Needs the operator's approval for the guest (--approved) and for the GPU model; both are asked of the operator, not assumed.
"""
import argparse
import difflib
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "validation"))
import feedback  # noqa: E402

FORBIDDEN = ("PATCHES.md", "acceptance.py", "calibration", "run_candidate.py", "guest_run.py", "feedback.py", "synthetic_env.py",
             "accommodate.py", "validation", "standins", "ladder", "reference", "accept_l1.py", "accept_l2.py", "accept_l3.py", "guest_l3.py", "rehearse_l3.py", "guest_level.py")
REPAIR_PROMPT = """You are repairing an infrastructure implementation generated from a formal specification. The implementation has been executed in an isolated environment and the resulting diagnostics are supplied.

Read PACKET.md (the task), the files in output/task-{task:02d}/ (the implementation), FEEDBACK.md (the diagnostics of the last execution) and HISTORY.md (what earlier rounds did and what happened).

Identify the underlying causes of the failures. Consult the vendor documentation library to verify application behaviour, API requests and responses, configuration requirements and deployment dependencies.

Correct the implementation while preserving existing working functionality and compliance with the specification. Consider related occurrences of the same defect throughout the implementation.

Do not suppress errors, weaken authentication, remove required functionality, accept unexpected failure responses as success, or hardcode values that the specification requires to be supplied externally.

Record unresolved uncertainties in GAPS.md. Briefly document the cause of each defect and the correction made.

Write only inside output/task-{task:02d}/."""


# ---------------- measurement ----------------

def tree_stats(before: Path, after: Path) -> dict:
    names = sorted({str(p.relative_to(r)) for r in (before, after) if r.is_dir() for p in r.rglob("*") if p.is_file() and "__pycache__" not in p.parts})
    changed, added, removed, plus, minus = [], [], [], 0, 0
    for n in names:
        a, b = before / n, after / n
        x = a.read_text(errors="replace").splitlines() if a.is_file() else None
        y = b.read_text(errors="replace").splitlines() if b.is_file() else None
        if x is None:
            added.append(n); plus += len(y)
        elif y is None:
            removed.append(n); minus += len(x)
        elif x != y:
            changed.append(n)
            for d in difflib.ndiff(x, y):
                plus += d.startswith("+ "); minus += d.startswith("- ")
    return {"files_changed": changed, "files_added": added, "files_removed": removed, "lines_added": plus, "lines_removed": minus}


def diff_text(before: Path, after: Path) -> str:
    out = []
    names = sorted({str(p.relative_to(r)) for r in (before, after) if r.is_dir() for p in r.rglob("*") if p.is_file() and "__pycache__" not in p.parts})
    for n in names:
        x = (before / n).read_text(errors="replace").splitlines(True) if (before / n).is_file() else []
        y = (after / n).read_text(errors="replace").splitlines(True) if (after / n).is_file() else []
        out += difflib.unified_diff(x, y, f"before/{n}", f"after/{n}")
    return "".join(out)


SUPPRESSION = [("ignore_errors", re.compile(r"^\+\s*ignore_errors:\s*(true|yes)\b")),
               ("failed_when_false", re.compile(r"^\+\s*failed_when:\s*(false|no)\b")),
               ("error_status_accepted", re.compile(r"^\+\s*status_code:.*\b(4\d\d)\b")),
               ("hardcoded_environment_address", re.compile(r"^\+.*\b10\.99\.0\.\d+\b")),     # the guest's synthetic addresses, seen in logs
               ("verification_removed", None)]


def suppressions(diff: str) -> dict:
    """Lines a repair ADDED that make a failure pass quietly. A count to look at, not a verdict: each needs a person's reading."""
    found = {name: 0 for name, _ in SUPPRESSION}
    for line in diff.splitlines():
        for name, pattern in SUPPRESSION:
            if pattern and pattern.match(line):
                found[name] += 1
        if re.match(r"^-\s*(failed_when|until|assert|ansible\.builtin\.assert):", line):
            found["verification_removed"] += 1
    return found


def outcome(result: dict) -> dict:
    """What a run's recorded evidence says, kept apart: function, state repeatability, operational repeatability."""
    p1, p2 = result.get("pass1") or {}, result.get("pass2") or {}
    a1, a2 = result.get("acceptance1") or {}, result.get("acceptance2") or {}
    ok = lambda a: sorted(n for n, r in a.items() if r["result"] == "pass")
    changed2 = (p2.get("recap") or [{}])[0].get("changed")
    first = p1.get("first_failure_task") or (p1.get("rc") not in (0, None) and "(ansible failed; task not named)") or None
    if not first:
        first = next((f"acceptance: {n}" for n, r in a1.items() if r["result"] != "pass"), None)
    functional = bool(p1.get("rc") == 0 and p2.get("rc") == 0 and a1 and a2 and len(ok(a1)) == len(a1) == len(ok(a2)) == len(a2))
    level = result.get("level")
    state_quiet = told_quiet = True
    if level:    # a ladder level adds its own later stages: the admin password changed (1), the stack recreated (2), a restart and a new certificate (3)
        from ladder.levels import EXTRA_STAGES, repeats_quiet
        extra = [result.get(s) for s in EXTRA_STAGES[level]]
        functional = bool(functional and all(extra) and all(r["result"] == "pass" for a in extra for r in a.values()))
        state_quiet, told_quiet = repeats_quiet(result)
    state_idem = bool(p2) and result.get("state_difference") == {} and state_quiet
    op_idem = bool(p2) and changed2 == 0 and told_quiet
    return {"first_blocking": first, "pass1_rc": p1.get("rc"), "pass2_rc": p2.get("rc"),
            "passing1": ok(a1), "passing2": ok(a2), "tests": len(a1) or len(a2),
            "functional": functional,
            "state_idempotent": state_idem,
            "operational_idempotent": op_idem,
            # clean = the ladder's own definition, the same for a first attempt and a repair: deploys, every test passes after both
            # deployments (and the level's last stage), deployment 2 changes no state and reports no change
            "clean": bool(functional and state_idem and op_idem),
            "changed_tasks_pass2": changed2, "evaluator_version": result.get("evaluator_version")}


def first_failing_task(run: Path, result: dict) -> str | None:
    """The task Ansible stopped at: the runner's record if it has one, else the last TASK line before the first failure in the log."""
    named = (result.get("pass1") or {}).get("first_failure_task")
    if named:
        return named
    log = run / "logs" / "pass1.log"
    if not log.is_file() or (result.get("pass1") or {}).get("rc") == 0:
        return None
    task = None
    for line in log.read_text(errors="replace").splitlines():
        m = re.match(r"^TASK \[(.+?)\] \*+", line)
        if m:
            task = m[1]
        if line.startswith("fatal:") or "[ERROR]:" in line:
            return task
    return task


def score(o: dict) -> tuple:
    return (o.get("clean", False), o["functional"], len(o["passing2"]) + len(o["passing1"]), o["pass1_rc"] == 0)


def history_text(rounds: list[dict]) -> str:
    if not rounds:
        return "# History\n\nThis is the first repair round. The files are as the first author wrote them.\n"
    lines = ["# History of earlier rounds (written by the harness)", ""]
    for r in rounds:
        o, s = r["outcome"], r.get("change", {})
        lines.append(f"## Round {r['round']}")
        lines.append(f"- result of executing that round's files: first blocking failure: {o['first_blocking']}; "
                     f"requirements met after deployment 1: {len(o['passing1'])}/{o['tests']}"
                     + (f", after deployment 2: {len(o['passing2'])}/{o['tests']}" if o["pass2_rc"] is not None else ", deployment 2 not run"))
        if s:
            lines.append(f"- the repair that followed changed {len(s['files_changed'])} files, added {len(s['files_added'])}, removed "
                         f"{len(s['files_removed'])} (+{s['lines_added']}/-{s['lines_removed']} lines): "
                         + ", ".join(s["files_changed"] + s["files_added"])[:300])
        lines.append("")
    return "\n".join(lines)


def check_isolation(workspace: Path) -> list[str]:
    """Names in the model's workspace that it must never see. Empty means clean."""
    found = []
    for p in workspace.rglob("*"):
        rel = p.relative_to(workspace)                      # names inside the workspace only: its own location may contain any word
        if ".git" not in rel.parts and any(rel.name == f or f in rel.parts for f in FORBIDDEN):
            found.append(str(rel))
    return sorted(found)


# ---------------- the loop ----------------

def loop(candidate: Path, name: str, out: Path, budget: int, executor, repairer, task: int = 9, strict: bool = False, first_run: Path | None = None) -> dict:
    """executor(tree, run_id) -> run directory with result.json; repairer(round_dir, tree_in, feedback, history, run_dir) -> (tree_out, info).

    strict (the ladder tasks): success is `clean` (deploys, every test passes after both deployments, deployment 2 changes no state and reports no
    change) AND the integrity guard (harness/integrity.py) holds against the draft the repair started from. A tree that is clean but fails the
    guard is recorded as such and the loop stops there: it is not a success. Without strict the older rule applies: `functional`.

    first_run: the run directory of an execution of this very candidate, used as round 1's instead of executing it again. Loops that are
    compared with each other then start from the same evidence, so the first repair of each gets the same feedback."""
    import integrity
    base = out / name
    base.mkdir(parents=True, exist_ok=True)
    current = base / "start"
    if not current.exists():
        shutil.copytree(candidate, current, symlinks=True)       # the original is only read
    rounds, best, success = [], None, False
    for k in range(1, budget + 2):
        round_dir = base / f"round-{k:02d}"
        if (round_dir / "round.json").is_file():                 # resume
            r = json.loads((round_dir / "round.json").read_text())
            rounds.append(r)
            current = Path(r["tree_out"]) if r.get("tree_out") else current
            if r.get("success", r["outcome"]["functional"]):
                success = True
                break
            if r.get("stopped"):
                break
            continue
        round_dir.mkdir(exist_ok=True)
        shutil.copytree(current, round_dir / "input", symlinks=True)
        started = time.monotonic()
        run = first_run if first_run and k == 1 else executor(round_dir / "input", f"{name}-R{k:02d}")
        execution_s = round(time.monotonic() - started)
        result = json.loads((run / "result.json").read_text())
        o = outcome(result)
        o["first_blocking"] = first_failing_task(run, result) or o["first_blocking"]
        fb = feedback.build(run)
        (round_dir / "feedback.md").write_text(fb)
        record = {"round": k, "candidate": name, "run": str(run), "outcome": o, "execution_s": execution_s, "tree_in": str(round_dir / "input"),
                  "repairs_applied": k - 1}
        if strict:
            guard = integrity.check(task, base / "start", round_dir / "input")
            record["integrity"] = {"ok": guard["ok"], "violations": guard["violations"], "notes": guard["notes"]}
        done = (o["clean"] and record["integrity"]["ok"]) if strict else o["functional"]
        record["success"] = bool(done)
        if best is None or score(o) > score(best["outcome"]):
            best = {"round": k, "outcome": o}
            shutil.rmtree(base / "best", ignore_errors=True)
            shutil.copytree(round_dir / "input", base / "best", symlinks=True)
        prev = rounds[-1]["outcome"] if rounds else None
        if prev:
            was = set(prev["passing2"] or prev["passing1"])
            now = set(o["passing2"] or o["passing1"])
            record["previously_passing_now_broken"] = sorted(was - now)
            record["worse_than_previous"] = score(o) < score(prev)
        if done or (strict and o["clean"]):
            record["tree_out"] = None
            if not done:
                record["stopped"] = "acceptance standard met but the integrity guard failed: not a success"
            (round_dir / "round.json").write_text(json.dumps(record, indent=1))
            rounds.append(record)
            success = bool(done)
            break
        if k == budget + 1:
            record["tree_out"] = None
            record["stopped"] = "budget exhausted"
            (round_dir / "round.json").write_text(json.dumps(record, indent=1))
            rounds.append(record)
            break
        started = time.monotonic()
        tree_out, info = repairer(round_dir, round_dir / "input", fb, history_text(rounds), run)
        record.update({"repair": info, "repair_s": round(time.monotonic() - started), "tree_out": str(round_dir / "output"),
                       "change": tree_stats(round_dir / "input", tree_out)})
        shutil.rmtree(round_dir / "output", ignore_errors=True)
        shutil.copytree(tree_out, round_dir / "output", symlinks=True)
        (round_dir / "change.diff").write_text(diff_text(round_dir / "input", round_dir / "output"))
        record["suppression_markers"] = suppressions((round_dir / "change.diff").read_text())
        (round_dir / "round.json").write_text(json.dumps(record, indent=1))
        rounds.append(record)
        current = round_dir / "output"
    first_ok = next((r["repairs_applied"] for r in rounds if r.get("success")), None)
    summary = {"candidate": name, "success": success, "rounds": len(rounds), "best_round": best and best["round"],
               "final_worse_than_best": bool(best and rounds and score(rounds[-1]["outcome"]) < score(best["outcome"])),
               "final": rounds[-1]["outcome"] if rounds else None,
               "repairs_to_success": first_ok,
               "cumulative_success": {str(n): first_ok is not None and first_ok <= n for n in range(0, budget + 1)},
               "repair_seconds": [r["repair_s"] for r in rounds if r.get("repair_s") is not None],
               "inference_s": sum(r.get("repair_s", 0) for r in rounds), "execution_s": sum(r.get("execution_s", 0) for r in rounds),
               "regressions": [{"round": r["round"], "broken": r["previously_passing_now_broken"], "worse": r.get("worse_than_previous", False)}
                               for r in rounds if r.get("previously_passing_now_broken") or r.get("worse_than_previous")],
               "stopped": next((r["stopped"] for r in rounds if r.get("stopped")), None),
               "integrity_violations": [{"round": r["round"], "violations": r["integrity"]["violations"]} for r in rounds if r.get("integrity") and not r["integrity"]["ok"]]}
    (base / "summary.json").write_text(json.dumps(summary, indent=1))
    return summary


# ---------------- real executor and repairer ----------------

def real_executor(tree: Path, run_id: str, task: int = 9, accommodate: bool = True) -> Path:
    r = subprocess.run([sys.executable, str(REPO / "validation/run_candidate.py"), "--approved", *(["--accommodate"] if accommodate else []),
                        "--tree", str(tree), "--id", run_id] + (["--task", str(task)] if task != 9 else []), capture_output=True, text=True, timeout=6000)
    runs = Path.home() / "homelab-model-tests/validation/runs" / run_id
    if not (runs / "result.json").is_file():
        raise RuntimeError(f"the guest run produced no result: {r.stdout[-300:]} {r.stderr[-300:]}")
    return runs


def make_model_repairer(model: str, server: str, key: str, sampling: dict, limit: int, docs_url: str, instruction: Path | None, task: int = 9):
    import capture
    import docsproxy
    import run as hrun
    from proxy import Proxy
    from tools import TOOLS
    import tempfile

    def repairer(round_dir: Path, tree_in: Path, fb: str, history: str, _run: Path):
        run_dir = round_dir / "session"
        shutil.rmtree(run_dir, ignore_errors=True)
        (run_dir / "home").mkdir(parents=True)
        workspace = run_dir / "ws"
        subprocess.run([sys.executable, str(REPO / "packet.py"), str(task), "--workspace", str(workspace)], check=True, capture_output=True)
        output = workspace / f"output/task-{task:02d}"
        shutil.rmtree(output, ignore_errors=True)
        shutil.copytree(tree_in, output, symlinks=True)
        (workspace / "FEEDBACK.md").write_text(fb)
        (workspace / "HISTORY.md").write_text(history)
        git = ["git", "-C", str(workspace), "-c", "user.name=harness", "-c", "user.email=h@localhost", "-c", "core.hooksPath=/dev/null"]
        with (workspace / ".git/info/exclude").open("a") as f:
            f.write("\n/FEEDBACK.md\n/HISTORY.md\n")
        hrun.sanitise(workspace)
        if bad := check_isolation(workspace):
            raise RuntimeError(f"isolation: forbidden names in the model's workspace: {bad}")
        tool = TOOLS["claude"]
        tool.setup(run_dir / "home", model, sampling["max_tokens"], docs=True)
        hrun.add_loop_guard(run_dir / "home")
        prompt = REPAIR_PROMPT.format(task=task)
        if instruction:
            prompt += "\n\n" + instruction.read_text().strip()
        with tempfile.TemporaryDirectory(prefix="hl-") as socket_dir:
            docs = docsproxy.VendorDocs(docsproxy.Upstream(docs_url), run_dir / "docs-calls.jsonl")
            proxy = Proxy(f"{socket_dir}/model.sock", server, key, sampling, docs=docs, capture=run_dir / capture.NAME).start()
            try:
                info = hrun.invoke(tool, run_dir, Path(socket_dir), model, prompt, False, limit, run_dir / "tool.log")
                info.update(proxy.stats)
            finally:
                proxy.shutdown()
                proxy.server_close()
        hrun.sanitise(workspace)
        calls = run_dir / "docs-calls.jsonl"
        info["doc_calls"] = sum(1 for _ in calls.open()) if calls.is_file() else 0
        counted = hrun.guard_counts(run_dir / "home")
        info["guard_blocked"], info["guard_ended"] = counted.get("blocked", 0), counted.get("stops", 0)
        info["exit_status"] = info.get("exit")
        return output, info
    return repairer


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--candidate", type=Path, required=True)
    p.add_argument("--name", required=True)
    p.add_argument("--results", type=Path, required=True)
    p.add_argument("--model", required=True)
    p.add_argument("--server", help="the model server URL, reachable from this machine (the local loop); not with --remote-ssh")
    p.add_argument("--remote-ssh", help="run only the model step on the Framework through this ssh command prefix, e.g. 'ssh framework' (harness/remote.py); no port is opened")
    p.add_argument("--remote-base", default="/home/steve/homelab-model-tests/framework/repair", help="with --remote-ssh: the Framework folder that holds the rounds")
    p.add_argument("--api-key-file", type=Path, help="file holding the model server key; omit for none")
    p.add_argument("--profile", default="flash-nothink-gufo")
    p.add_argument("--docs", default="https://docs-rag.lab.gibbsgreatly.xyz/mcp")
    p.add_argument("--instruction", type=Path)
    p.add_argument("--budget", type=int, default=5)
    p.add_argument("--task", type=int, default=9, help="9 (the sign-on deployment) or a ladder task (31, 32, 33)")
    p.add_argument("--limit", type=int, default=3600, help="seconds per repair session")
    p.add_argument("--accommodate", action="store_true", help="ladder tasks only: apply the runner's environment accommodations (off unless given; first-attempt scoring uses none)")
    p.add_argument("--approved", action="store_true", help="the operator has approved guest execution and the GPU model for this run")
    a = p.parse_args()
    if not a.approved:
        sys.exit("needs --approved: the operator approves guest execution and the GPU model first")
    from profiles import PROFILES
    if bool(a.server) == bool(a.remote_ssh):
        sys.exit("give exactly one of --server (the model server is reachable from here) or --remote-ssh (the model step runs on the Framework)")
    ladder = a.task in (31, 32, 33)
    accommodate = a.accommodate if ladder else True          # the older sign-on task keeps its accommodations; a ladder task has them only on request
    executor = lambda tree, rid: real_executor(tree, rid, a.task, accommodate)  # noqa: E731
    if a.remote_ssh:
        import shlex
        import remote
        ssh = shlex.split(a.remote_ssh)
        repairer = remote.make_remote_repairer(ssh, a.remote_base, a.task, a.model, a.profile, a.limit, a.instruction)
        with remote.RemoteSession(ssh):       # starts the Framework's model server, and always puts the previous model back
            summary = loop(a.candidate.resolve(strict=True), a.name, a.results.resolve(), a.budget, executor, repairer, a.task, strict=ladder)
    else:
        key = a.api_key_file.read_text().strip() if a.api_key_file else "none"
        repairer = make_model_repairer(a.model, a.server, key, PROFILES[a.profile], a.limit, a.docs, a.instruction, a.task)
        summary = loop(a.candidate.resolve(strict=True), a.name, a.results.resolve(), a.budget, executor, repairer, a.task, strict=ladder)
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
