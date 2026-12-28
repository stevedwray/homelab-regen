#!/usr/bin/env python3
"""Paired repairs: the same failed drafts, with the same first diagnostics, repaired once in each arm. Runs on the Framework itself, like stage.py.

    python3 harness/paired.py PLAN.json pilot|first|repairs|analyse|all --approved [--block N]

PLAN (harness/experiment-config/phase-d-pairs.json) names the arms with their profiles, the pairs in blocks, the budget and the rule. A block is one
approval. Every step checks the frozen configuration before and after, skips what is finished and stops with the reason in BASE/stage.log.

  pilot     the plan's pilot repairs and drafts: do they work, and how long do they take. Nothing is executed in a guest and nothing is judged.
  first     each draft of the block executed once in its guest. Both arms start from this run, so their first feedback is the same text.
  repairs   up to `budget` repairs per arm and draft, fresh sessions; the arm that goes first alternates (GPU; restores the loaded model)
  analyse   BASE/analysis-block-N.json and .txt over all blocks up to N: wins, losses, ties, the rule, regressions, integrity, cost
"""
import argparse
import fcntl
import hashlib
import json
import statistics
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import autorepair  # noqa: E402
import capture  # noqa: E402
import remote  # noqa: E402
from profiles import PROFILES  # noqa: E402
from stage import DOCS, MODEL, REPO, RUNS, Stage, Stop  # noqa: E402

SSH = ["bash", "-c"]        # the Framework talks to itself; remote.py is unchanged


def tree_sha(tree: Path) -> str:
    """One hash over the names and contents of a draft's files."""
    h = hashlib.sha256()
    for p in sorted(x for x in Path(tree).rglob("*") if x.is_file()):
        h.update(f"{p.relative_to(tree)}\0{hashlib.sha256(p.read_bytes()).hexdigest()}\n".encode())
    return h.hexdigest()


class Paired(Stage):
    def __init__(self, plan: dict, block: int = 1, base: Path | None = None, runs: Path = RUNS):
        super().__init__({**plan, "batches": []}, base, runs)
        self.block, self.arms = block, plan["arms"]
        self.pairs = [p for p in plan["pairs"] if p["block"] == block]

    def candidate(self, pair: dict) -> Path:
        tree = Path(pair["candidate"]).expanduser()
        if not tree.is_dir() or tree_sha(tree) != pair["sha256"]:
            raise Stop(f"{pair['name']}: the draft is missing or is not the one the plan names")
        return tree

    def start_id(self, pair: dict) -> str:
        return f"{self.plan['name']}-{pair['name']}-start"

    def execute(self, tree: Path, run_id: str, task: int) -> Path:
        """One guest run. A finished one is only reused by the caller; anything left under this name is kept under another."""
        self.aside(self.runs / run_id)
        return autorepair.real_executor(tree, run_id, task, False)

    def first_step(self) -> None:
        for pair in self.pairs:
            tree, rid = self.candidate(pair), self.start_id(pair)
            if not (self.runs / rid / "result.json").is_file():
                self.execute(tree, rid, pair["task"])
                self.log(f"{rid} finished")
        self.log(f"block {self.block} first runs complete")

    def failed_again(self) -> list[dict]:
        """The pairs whose draft failed in this run too. One that passes needs no repair and leaves the comparison, in both arms."""
        import integrity
        keep = []
        for pair in self.pairs:
            tree = self.candidate(pair)
            clean = autorepair.outcome(json.loads((self.runs / self.start_id(pair) / "result.json").read_text()))["clean"]
            if not (clean and integrity.check(pair["task"], tree, tree)["ok"]):
                keep.append(pair)
        return keep

    def repairer(self, arm: str, task: int, sessions: str):
        return remote.make_remote_repairer(SSH, str(self.base / sessions), task, MODEL, self.arms[arm], self.plan["limit"])

    def order(self) -> list[tuple[dict, str]]:
        arms = list(self.arms)
        return [(pair, arm) for i, pair in enumerate(self.failed_again()) for arm in (arms if i % 2 == 0 else arms[::-1])]

    def repairs_step(self) -> None:
        self.need(f"block {self.block} first runs complete")
        if str(REPO) != remote.REMOTE_ROOT:
            raise Stop(f"repairs run from {remote.REMOTE_ROOT} on the Framework, not from {REPO}")
        before = self.library()
        jobs = self.order()
        left = [(p, a) for p, a in jobs if not (self.base / "repairs" / a / p["name"] / "summary.json").is_file()]
        if left:
            with remote.RemoteSession(SSH):
                for pair, arm in left:
                    out = self.base / "repairs" / arm
                    for folder in sorted((out / pair["name"]).glob("round-??")):
                        if not (folder / "round.json").is_file():
                            self.aside(folder)
                    began = time.monotonic()
                    autorepair.loop(self.candidate(pair), pair["name"], out, self.plan["budget"],
                                    lambda tree, rid, t=pair["task"], a=arm: self.execute(tree, f"{self.plan['name']}-{a}-{rid}", t),
                                    self.repairer(arm, pair["task"], f"sessions/{arm}"), pair["task"], strict=True, first_run=self.runs / self.start_id(pair))
                    self.log(f"{pair['name']} {arm} finished {time.monotonic() - began:.0f}s")
        if self.library() != before:
            raise Stop("the library changed during the repairs")
        if bad := [w for p, a in jobs for w in self.unusable_pair(p, a)]:
            raise Stop("repairs to look at before the analysis:\n" + "\n".join(bad))
        self.log(f"block {self.block} repairs complete")

    def sessions(self, pair: dict, arm: str) -> list[Path]:
        return sorted((self.base / "repairs" / arm / pair["name"]).glob("round-??/remote-out"))

    def unusable_pair(self, pair: dict, arm: str) -> list[str]:
        """Signs that the machine and not the model spoiled a repair, or that an arm did not run as itself."""
        thinks, found = "thinking" in PROFILES[self.arms[arm]], []
        for out in self.sessions(pair, arm):
            where = f"{pair['name']} {arm} {out.parent.name}"
            found += [f"{where}: {w}" for w in session_faults(out, thinks)]
        return found

    # ---- pilot

    def pilot_step(self) -> None:
        """Repairs from saved feedback and first drafts, without a guest. Results: BASE/pilot/report.json."""
        pilot, root, rows = self.plan["pilot"], self.base / "pilot", []
        with remote.RemoteSession(SSH):
            for item in pilot["repairs"]:
                for arm in item["arms"]:
                    d = root / "repairs" / arm / item["name"] / "round-01"
                    if not (d / "remote-out/info.json").is_file():
                        self.aside(d)
                        d.mkdir(parents=True)
                        self.repairer(arm, item["task"], f"pilot/sessions/{arm}")(d, self.candidate(item), Path(item["feedback"]).expanduser().read_text(), autorepair.history_text([]), d)
                    info = json.loads((d / "remote-out/info.json").read_text())
                    rows.append(self.pilot_row(f"repair {item['name']}", arm, info, d / "remote-out"))
            for item in pilot["drafts"]:
                level = item["task"] - 30
                out = root / f"drafts-{item['arm']}"
                out.mkdir(parents=True, exist_ok=True)
                (out / "server.json").write_text('{"url": "http://127.0.0.1:8090", "ssh": "local"}\n')
                subprocess.run([sys.executable, str(HERE / "repair.py"), "build", "--model", MODEL, "--profile", self.arms[item["arm"]], "--external", "--results", str(out),
                                "--drafts", f"{item['task']}:{item['number']}", "--limit", str(self.plan["limit"]), "--vendor-docs", DOCS,
                                "--instruction", str(HERE / f"arms/research-l{level}.md")], cwd=REPO, check=False)
                folder = out / f"drafts/{MODEL}/task-{item['task']}-r{item['number']}"
                if not (folder / "result.json").is_file():
                    raise Stop(f"the pilot draft of task {item['task']} gave no result")
                rows.append(self.pilot_row(f"draft task {item['task']}", item["arm"], json.loads((folder / "result.json").read_text())["rounds"][0], folder))
        (root / "report.json").write_text(json.dumps(rows, indent=1))
        self.log("pilot complete")

    def pilot_row(self, what: str, arm: str, info: dict, folder: Path) -> dict:
        records = capture.read(folder / capture.NAME) if (folder / capture.NAME).is_file() else []
        return {"what": what, "arm": arm, **{k: info.get(k) for k in ("exit", "seconds", "requests", "errors", "completion_tokens", "prompt_tokens", "cap_hits")},
                "thinking": capture.thinking(records), "faults": session_faults(folder, "thinking" in PROFILES[self.arms[arm]]),
                "slowest_request_s": max((r["seconds"] for r in records), default=None)}

    # ---- analysis

    def row(self, pair: dict) -> dict:
        out = {"name": pair["name"], "task": pair["task"], "kind": pair["kind"], "block": pair["block"]}
        for arm in self.arms:
            base = self.base / "repairs" / arm / pair["name"]
            s = json.loads((base / "summary.json").read_text())
            infos = [json.loads((o / "info.json").read_text()) for o in self.sessions(pair, arm)]
            out[arm] = {"repairs_to_success": s["repairs_to_success"], "clean1": s["cumulative_success"]["1"], "clean2": s["cumulative_success"]["2"],
                        "regressions": s["regressions"], "integrity_violations": s["integrity_violations"], "stopped": s["stopped"], "final": s["final"]["first_blocking"],
                        "inference_s": s["inference_s"], **{k: sum(i.get(k) or 0 for i in infos) for k in ("requests", "prompt_tokens", "completion_tokens", "cap_hits")}}
        return out

    def analyse_step(self) -> None:
        self.need(f"block {self.block} repairs complete")
        rows = []
        for n in range(1, self.block + 1):
            part = Paired(self.plan, n, self.base, self.runs)
            rows += [part.row(p) for p in part.failed_again()]
        got = decide(rows, self.plan["rule"], self.block, list(self.arms))
        (self.base / f"analysis-block-{self.block}.json").write_text(json.dumps({"decision": got, "rows": rows}, indent=1))
        (self.base / f"analysis-block-{self.block}.txt").write_text(render(rows, got, list(self.arms)))
        self.log(f"block {self.block} analysis complete")


def session_faults(folder: Path, thinks: bool) -> list[str]:
    file, found = folder / capture.NAME, []
    if not file.is_file():
        return ["no capture"]
    records = capture.read(file)
    seen = capture.thinking(records)
    if not seen["replies"]:
        found.append("no reply in the capture")
    if thinks and not seen["with_thinking"]:
        found.append("no thinking in the thinking arm")
    if not thinks and seen["with_thinking"]:
        found.append(f"thinking in {seen['with_thinking']} replies of the arm without it")
    if refused := [r["status"] for r in records if r["path"] == "/v1/messages" and r["status"] != 200]:
        found.append(f"{len(refused)} requests refused or failed ({refused[0]})")
    if subprocess.run([sys.executable, str(HERE / "capture.py"), str(file)], capture_output=True).returncode:
        found.append("the capture is not clean")
    calls = folder / "docs-calls.jsonl"
    if calls.is_file() and (n := sum(bool(json.loads(line).get("failed")) for line in calls.open())):
        found.append(f"the library did not answer {n} calls")
    return found


def decide(rows: list[dict], rule: dict, block: int, arms: list[str]) -> dict:
    """Wins and losses of the second arm against the first, clean after at most two repairs, and what the plan says follows."""
    base, new = arms
    count = lambda key: {"wins": sum(r[new][key] and not r[base][key] for r in rows), "losses": sum(r[base][key] and not r[new][key] for r in rows),
                         "both": sum(r[new][key] and r[base][key] for r in rows), "neither": sum(not r[new][key] and not r[base][key] for r in rows)}
    two = count("clean2")
    lead = two["wins"] - two["losses"]
    if block < rule["blocks"]:
        follows = "confirm" if lead >= rule["confirm_early"] else "stop" if lead <= rule["stop_early"] else "next block"
    else:
        follows = "confirm" if lead >= rule["confirm"] else "stop"
    return {"pairs": len(rows), "after_two": two, "after_one": count("clean1"), "lead": lead, "follows": follows}


def render(rows: list[dict], got: dict, arms: list[str]) -> str:
    out = [f"{got['pairs']} pairs. After two repairs: {got['after_two']}, lead {got['lead']}, follows: {got['follows']}", f"After one repair: {got['after_one']}"]
    for arm in arms:
        v = [r[arm] for r in rows]
        clean, spent, tokens = sum(x["clean2"] for x in v), sum(x["inference_s"] for x in v), sum(x["completion_tokens"] for x in v)
        out.append(f"{arm}: clean after one {sum(x['clean1'] for x in v)}, after two {clean}; regressions {sum(bool(x['regressions']) for x in v)}, integrity {sum(bool(x['integrity_violations']) for x in v)}, "
                   f"limit hits {sum(x['cap_hits'] for x in v)}; model time {spent} s, median {statistics.median(x['inference_s'] for x in v):g} s per draft, tokens written {tokens}; "
                   + (f"{spent / clean:.0f} s and {tokens / clean:.0f} tokens per clean draft" if clean else "no clean draft"))
    for r in rows:
        out.append(f"{r['name']} ({r['kind']}): " + "; ".join(f"{a} {r[a]['repairs_to_success'] or 'not clean, ' + str(r[a]['stopped'] or '') + ', at: ' + str(r[a]['final'])[:80]}" for a in arms))
    return "\n".join(out) + "\n"


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("plan", type=Path)
    p.add_argument("step", choices=["pilot", "first", "repairs", "analyse", "all"])
    p.add_argument("--block", type=int, default=1)
    p.add_argument("--approved", action="store_true", help="the operator has approved the GPU and guest work of this step and block")
    a = p.parse_args()
    if a.step != "analyse" and not a.approved:
        sys.exit("needs --approved: the operator approves GPU and guest work first")
    job = Paired(json.loads(a.plan.read_text()), a.block)
    if a.step != "pilot" and not job.pairs:
        sys.exit(f"the plan has no pairs in block {a.block}")
    job.base.mkdir(parents=True, exist_ok=True)
    everyone = (Path.home() / "homelab-model-tests/stage.lock").open("w")
    try:
        fcntl.flock(everyone, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        sys.exit("a stage is already running on this machine")
    try:
        for step in (["first", "repairs", "analyse"] if a.step == "all" else [a.step]):
            job.frozen()
            job.log(f"step {step}, block {a.block}")
            getattr(job, f"{step}_step")()
            job.frozen()
    except Stop as why:
        job.log(f"STOPPED: {why}")
        print(why, file=sys.stderr)
        return 1
    except Exception as error:      # noqa: BLE001 - nobody watches a detached run, so the reason goes in the log
        job.log(f"STOPPED: {type(error).__name__}: {str(error)[:400]}")
        raise
    job.log("DONE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
