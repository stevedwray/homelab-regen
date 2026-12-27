#!/usr/bin/env python3
"""One stage of an experiment from the first draft to the last repair, run on the Framework itself. No other machine needs to be on, except the test guests'
host and the documentation library.

    python3 harness/stage.py PLAN.json drafts|score|analyse|repairs|all --approved

PLAN (harness/experiment-config/phase-e-stage1.json) names the frozen configuration, the results folder, the batches and the repair budget. Every step checks the
configuration before and after, skips what is finished, and stops with the reason in BASE/stage.log. Running it again carries on. The log never holds a result:
no counts are looked at before the drafts and guest runs of a stage are complete.

  drafts   harness/arms/run.sh for each batch (GPU; restores the model that was loaded); then the library's counts, the captures and the corrected pages are checked
  score    every draft twice from its guest's clean snapshot, one run at a time (run_candidate.py stages all files through one path on the host)
  analyse  BASE/analysis.json, analysis.txt and blind/: the failures under code names, to be classed before analysis.txt is read
  repairs  harness/repair_batch.py for every draft that is not a clean first draft (GPU; restores the model that was loaded)
"""
import argparse
import fcntl
import hashlib
import json
import os
import shutil
import statistics
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path[:0] = [str(REPO), str(HERE), str(REPO / "validation")]
import capture  # noqa: E402
import docsproxy  # noqa: E402

MODEL = "qwen3.8-flash-next-q4-gufo"
DOCS = "https://docs-rag.lab.gibbsgreatly.xyz/mcp"
RUNS = Path.home() / "homelab-model-tests/validation/runs"
COUNTS = ("tasks", "checks", "extra_checks", "code_lines", "seconds", "requests", "tokens", "lookups")


class Stop(Exception):
    """The stage cannot go on; the message says why."""


class Stage:
    def __init__(self, plan: dict, base: Path | None = None, runs: Path = RUNS):
        self.plan, self.runs = plan, runs
        self.base = base or Path(plan["base"]).expanduser()
        self.drafts = [{"level": b["level"], "arm": arm, "r": r, "arms": b["arms"]} for b in plan["batches"] for r in range(1, b["repeats"] + 1) for arm in b["arms"]]

    def log(self, text: str) -> None:
        with (self.base / "stage.log").open("a") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + text + "\n")

    def folder(self, d: dict) -> Path:
        return self.base / f"level-{d['level']}/results-{d['arm']}/drafts/{MODEL}/task-3{d['level']}-r{d['r']}"

    def name(self, d: dict) -> str:
        return f"{self.plan['name']}-L{d['level']}-{d['arm']}-r{d['r']}"

    def frozen(self) -> None:
        r = subprocess.run([sys.executable, str(HERE / "freeze.py"), "verify", str(REPO / self.plan["configuration"])], capture_output=True, text=True)
        if r.returncode:
            raise Stop(f"the configuration is not the frozen one:\n{r.stdout[-1500:]}{r.stderr[-500:]}")

    # ---- drafts

    def library(self) -> list[dict]:
        answer = docsproxy.Upstream(DOCS).request("tools/call", {"name": "list_components", "arguments": {}})
        found = docsproxy.objects("\n".join(c.get("text", "") for c in answer.get("content") or []))
        if not found:
            raise Stop("the documentation library lists no components")
        return sorted(({k: c.get(k) for k in ("component", "version", "files", "chunks")} for c in found), key=lambda c: c["component"])

    def drafts_step(self) -> None:
        before = self.base / "library-before.json"
        if not before.is_file():
            before.write_text(json.dumps(self.library(), indent=1))
        for b in self.plan["batches"]:
            out = self.base / f"level-{b['level']}"
            mine = [d for d in self.drafts if d["level"] == b["level"]]
            if all((self.folder(d) / "result.json").is_file() for d in mine):
                continue
            self.log(f"drafts of level {b['level']}: {len(mine)}")
            subprocess.run(["bash", str(HERE / "arms/run.sh"), str(out)], check=False,
                           env={**os.environ, "ARMS": " ".join(b["arms"]), "TASK": str(30 + b["level"]), "REPEATS": str(b["repeats"]),
                                "CHECKLIST": str(HERE / f"arms/research-l{b['level']}.md")})
            missing = [self.name(d) for d in mine if not (self.folder(d) / "result.json").is_file()]
            if missing:
                raise Stop(f"level {b['level']}: no result for {', '.join(missing)}; see {out}/run.log")
            time.sleep(20)
        (self.base / "library-after.json").write_text(json.dumps(self.library(), indent=1))
        if before.read_text() != (self.base / "library-after.json").read_text():
            raise Stop("the library changed during the drafts: the batch cannot be used for the comparison")
        bad = [f"{self.name(d)}: {why}" for d in self.drafts for why in self.unusable(d)]
        if bad:
            raise Stop("drafts to look at before scoring:\n" + "\n".join(bad))
        self.log("drafts complete")

    def unusable(self, d: dict) -> list[str]:
        """Signs that the machine, not the model, spoiled a draft, or that its capture holds something it should not."""
        folder, found = self.folder(d), []
        result = json.loads((folder / "result.json").read_text())
        if bool(result.get("vendor_pages_sha")) != (d["arm"] in ("R", "Q")):
            found.append("corrected pages do not match the arm")
        for call in self.calls(d):
            if call.get("failed"):
                found.append(f"the library did not answer a {call['tool']}")
            if call.get("not_corrected"):
                found.append(f"uncorrected page: {', '.join(call['not_corrected'])}")
        if subprocess.run([sys.executable, str(HERE / "capture.py"), str(folder / capture.NAME)], capture_output=True).returncode:
            found.append("the capture is missing or not clean")
        return found

    def calls(self, d: dict) -> list[dict]:
        file = self.folder(d) / "docs-calls.jsonl"
        return [json.loads(line) for line in file.open()] if file.is_file() else []

    # ---- guest runs

    def order(self) -> list[tuple[dict, str]]:
        """Both halves of the guest runs; the arms take turns, and the second half goes through them the other way round."""
        jobs = []
        for half in "ab":
            for b in self.plan["batches"]:
                n = len(b["arms"])
                for r in range(1, b["repeats"] + 1):
                    arms = [b["arms"][(i + r - 1) % n] for i in range(n)]
                    jobs += [({"level": b["level"], "arm": arm, "r": r}, half) for arm in (arms if half == "a" else reversed(arms))]
        return jobs

    def playbook(self, d: dict) -> bool:
        return len(list((self.folder(d) / "output-1").rglob("deploy.yml"))) == 1

    def score_step(self) -> None:
        self.need("drafts complete")
        (self.base / "score-logs").mkdir(exist_ok=True)
        jobs, missing = self.order(), []
        for i, (d, half) in enumerate(jobs, 1):
            rid, tree = f"{self.name(d)}-{half}", self.folder(d) / "output-1"
            if (self.runs / rid / "result.json").is_file():
                continue
            if not self.playbook(d):
                self.log(f"{i}/{len(jobs)} {rid}: the draft has no single playbook, nothing to run")
                continue
            self.aside(self.runs / rid)
            if subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=20", "root@pve-test-vm.gibbsgreatly.xyz", "true"]).returncode:
                raise Stop("the test guests' host does not answer")
            began = time.monotonic()
            with (self.base / f"score-logs/{rid}.txt").open("w") as f:
                try:
                    subprocess.run([sys.executable, str(REPO / "validation/run_candidate.py"), "--approved", "--tree", str(tree), "--id", rid, "--task", str(30 + d["level"])],
                                   cwd=REPO, stdout=f, stderr=subprocess.STDOUT, timeout=6000)
                except subprocess.TimeoutExpired:
                    pass
            have = (self.runs / rid / "result.json").is_file()
            missing = [] if have else [*missing, rid]
            self.log(f"{i}/{len(jobs)} {rid} {'finished' if have else 'NO RESULT'} {time.monotonic() - began:.0f}s")
            if len(missing) == 2:
                raise Stop("two guest runs in a row gave no result")
        left = [f"{self.name(d)}-{h}" for d, h in jobs if self.playbook(d) and not (self.runs / f"{self.name(d)}-{h}/result.json").is_file()]
        if left:
            raise Stop(f"guest runs without a result: {', '.join(left)}")
        self.log("scoring complete")

    def aside(self, folder: Path) -> None:
        """An unfinished folder is kept under another name, never deleted."""
        if folder.exists():
            folder.rename(folder.with_name(f"{folder.name}.interrupted-{time.time_ns()}"))
            self.log(f"unfinished {folder.name} set aside")

    def need(self, line: str) -> None:
        log = self.base / "stage.log"
        if not log.is_file() or not any(x.rstrip().endswith(" " + line) for x in log.open()):
            raise Stop(f"needs '{line}' in stage.log first")

    # ---- analysis

    def judged(self, run: Path) -> dict:
        import autorepair
        if not (run / "result.json").is_file():
            return {"clean": False, "functional": False, "first_blocking": "no playbook to run", "message": ""}
        result = json.loads((run / "result.json").read_text())
        o = autorepair.outcome(result)
        o["first_blocking"] = autorepair.first_failing_task(run, result) or o["first_blocking"]
        o["message"] = str((result.get("pass1") or {}).get("first_failure_message") or "")[:300]
        return o

    def row(self, d: dict) -> dict:
        import complexity
        import exact_values
        import integrity
        folder, task = self.folder(d), 30 + d["level"]
        tree, runs = folder / "output-1", [self.judged(self.runs / f"{self.name(d)}-{h}") for h in "ab"]
        made, calls = json.loads((folder / "result.json").read_text())["rounds"][0], self.calls(d)
        out = {"name": self.name(d), "level": d["level"], "arm": d["arm"], "r": d["r"], "runs": runs, "disagree": runs[0]["clean"] != runs[1]["clean"],
               "seconds": made["seconds"], "requests": made["requests"], "tokens": made["completion_tokens"], "lookups": len(calls),
               "opened": sorted({c["arguments"]["file_path"] for c in calls if c["tool"] == "get_document" and not c.get("error")}),
               "corrected": sorted({p for c in calls for p in c.get("corrected", [])})}
        if not tree.is_dir():
            return {**out, "clean": False, "guard": False, "strict": False, "damaged": [], "different": [], "tasks": 0, "checks": 0, "extra_checks": 0, "code_lines": 0}
        guard, values, size = integrity.check(task, tree, tree), exact_values.compare(task, tree), complexity.count(task, tree)
        return {**out, "clean": all(o["clean"] for o in runs) and guard["ok"], "guard": guard["ok"], "strict": integrity.check_first_draft(task, tree)["ok"],
                "damaged": values["damaged"], "different": values["different"], **{k: size[k] for k in COUNTS[:4]}}

    def analyse_step(self) -> None:
        self.need("scoring complete")
        rows = [self.row(d) for d in self.drafts]
        (self.base / "analysis.json").write_text(json.dumps(rows, indent=1, default=str))
        (self.base / "analysis.txt").write_text(render(rows, self.plan.get("rule")))
        self.blind(rows)
        self.log("analysis complete")

    def blind(self, rows: list[dict]) -> None:
        """The failed drafts under code names: files and evidence without the arm. GAPS.md is left out, it shows which checklist was used."""
        out, key = self.base / "blind", {}
        if out.exists():
            return
        for row in rows:
            if row["clean"]:
                continue
            code = hashlib.sha256(row["name"].encode()).hexdigest()[:8]
            key[code] = row["name"]
            tree = self.folder(row) / "output-1"
            if tree.is_dir():
                shutil.copytree(tree, out / code / "files", symlinks=True, ignore=shutil.ignore_patterns("GAPS.md"))
            (out / code).mkdir(parents=True, exist_ok=True)
            (out / code / "evidence.json").write_text(json.dumps(row["runs"], indent=1, default=str))
        (self.base / "blind-key.json").write_text(json.dumps(key, indent=1))

    # ---- repairs

    def manifest(self, rows: list[dict]) -> list[dict]:
        failed = {r["name"] for r in rows if not r["clean"]}
        return [{"name": self.name(d).replace(self.plan["name"], self.plan["name"] + "rep", 1), "task": 30 + d["level"], "candidate": str(self.folder(d) / "output-1")}
                for d, half in self.order() if half == "a" and self.name(d) in failed and self.playbook(d)]

    def repairs_step(self) -> None:
        self.need("analysis complete")
        import remote
        if str(REPO) != remote.REMOTE_ROOT:
            raise Stop(f"repairs run from {remote.REMOTE_ROOT} on the Framework, not from {REPO}")
        manifest, results = self.base / "repair-manifest.json", self.base / "repairs"
        if not manifest.is_file():
            manifest.write_text(json.dumps(self.manifest(json.loads((self.base / "analysis.json").read_text())), indent=1))
        for item in json.loads(manifest.read_text()):       # a round the machine interrupted is made again
            for folder in sorted((results / item["name"]).glob("round-??")):
                if not (folder / "round.json").is_file():
                    self.aside(folder)
        self.log(f"repairs of {len(json.loads(manifest.read_text()))} drafts")
        with (self.base / "repairs.txt").open("a") as f:
            rc = subprocess.run([sys.executable, str(HERE / "repair_batch.py"), "--manifest", str(manifest), "--results", str(results), "--remote-ssh", "bash -c",
                                 "--remote-base", str(self.base / "repair-sessions"), "--model", MODEL, "--budget", str(self.plan["budget"]), "--approved"],
                                stdout=f, stderr=subprocess.STDOUT).returncode
        if rc:
            raise Stop(f"the repair batch stopped, exit {rc}; see {self.base}/repairs.txt")
        self.log("repairs complete")


def decide(rows: list[dict], rule: dict) -> dict:
    """The screening rule of the plan: which arm is the candidate, and whether it goes on."""
    clean = {arm: sum(r["clean"] for r in rows if r["arm"] == arm and r["level"] == rule["level"]) for arm in (rule["control"], rule["first"], rule["second"])}
    candidate = rule["second"] if clean[rule["second"]] - clean[rule["first"]] >= rule["second_needs"] else rule["first"]
    return {"clean": clean, "candidate": candidate, "goes_on": clean[candidate] - clean[rule["control"]] >= rule["needs"]}


def render(rows: list[dict], rule: dict | None) -> str:
    out = []
    for level, arm in dict.fromkeys((r["level"], r["arm"]) for r in rows):
        v = [r for r in rows if (r["level"], r["arm"]) == (level, arm)]
        both = lambda key: sum(all(o.get(key) for o in r["runs"]) for r in v)
        out.append(f"L{level} {arm}: CLEAN {sum(r['clean'] for r in v)}/{len(v)}, functional {both('functional')}, runs disagree {sum(r['disagree'] for r in v)}, guard {sum(r['guard'] for r in v)}, "
                   f"strict {sum(r['strict'] for r in v)}, damaged values {sum(bool(r['damaged']) for r in v)}, read a corrected page {sum(bool(r['corrected']) for r in v)}")
        out.append("   " + ", ".join(f"{k} {statistics.median(r[k] for r in v):g} ({min(r[k] for r in v)} to {max(r[k] for r in v)})" for k in COUNTS))
    if rule:
        d = decide(rows, rule)
        out.append(f"rule: {d['clean']}, candidate {d['candidate']}, " + ("go to stage 2" if d["goes_on"] else "no stage 2; this does not show that there is no benefit"))
    for r in rows:
        out.append(f"{r['name']} {'CLEAN' if r['clean'] else 'not'} " + " ".join("ok" if o["clean"] else f"[{str(o['first_blocking'])[:90]} | second deployment changed {o.get('changed_tasks_pass2')} | {o['message'][:140]}]" for o in r["runs"]))
    return "\n".join(out) + "\n"


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("plan", type=Path)
    p.add_argument("step", choices=["drafts", "score", "analyse", "repairs", "all"])
    p.add_argument("--approved", action="store_true", help="the operator has approved the GPU and guest work of this step")
    a = p.parse_args()
    if a.step != "analyse" and not a.approved:
        sys.exit("needs --approved: the operator approves GPU and guest work first")
    stage = Stage(json.loads(a.plan.read_text()))
    stage.base.mkdir(parents=True, exist_ok=True)
    mine = (stage.base / "stage.lock").open("w")
    everyone = (Path.home() / "homelab-model-tests/stage.lock").open("w")        # two stages would mix their files on the guests' host
    try:
        for lock in (mine, everyone):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        sys.exit("a stage is already running on this machine")
    try:
        for step in (["drafts", "score", "analyse", "repairs"] if a.step == "all" else [a.step]):
            stage.frozen()
            stage.log(f"step {step}")
            getattr(stage, f"{step}_step")()
            stage.frozen()
    except Stop as why:
        stage.log(f"STOPPED: {why}")
        print(why, file=sys.stderr)
        return 1
    except Exception as error:      # noqa: BLE001 - nobody watches a detached run, so the reason goes in the log
        stage.log(f"STOPPED: {type(error).__name__}: {str(error)[:400]}")
        raise
    stage.log("DONE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
