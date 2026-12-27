#!/usr/bin/env python3
"""Paired repair experiment: different reviewers get identical copies of the same first attempts.

    python3 harness/repair.py build  --results <folder> --model <id> --profile <name> --drafts 3:1 5:1 5:2
    python3 harness/repair.py repair --results <folder> --model <id> --profile <name>
    python3 harness/repair.py report --results <folder>

build makes one first attempt per task:number, with no fix round. repair gives every draft, unchanged, to the model in
a new session with the packet and the checker's FAIL lines. The extra checks are not shown to it, except with
--feed-invented: that adds the invented environment variables, repairs only the drafts that have some and records them
as reviewer <model>+invented. Both stages use the
loop guard and skip work already recorded. Uses <results>/server.json; --external and --server as in run.py.
"""
import argparse
import hashlib
import json
import shutil
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import docsproxy  # noqa: E402
import run  # noqa: E402
from profiles import PROFILES  # noqa: E402
from proxy import Proxy  # noqa: E402
from tools import TOOLS  # noqa: E402


def review_prompt(task: int, fails: list[str], invented: list[str] = ()) -> str:
    check = ("An automated check reported these failures:\n" + "\n".join(f"FAIL {line}" for line in fails)) if fails else \
        "An automated check reported no failures. It only tests that required facts are present."
    return (f"Read PACKET.md. Another builder wrote the files in output/task-{task:02d}/ for this task. Review and "
            f"repair them: check the whole implementation against PACKET.md yourself, including parts the check below "
            f"does not mention, and fix what is wrong or missing. Do not rewrite what is already right. Record anything "
            f"you are unsure of in GAPS.md. Write only inside output/task-{task:02d}/.\n\n{check}"
            + ("\n\nThe files also read these environment variables, which PACKET.md never names, so nothing will set "
               "them:\n" + "\n".join(invented) if invented else ""))


def hashes(folder: Path) -> dict:
    return {str(p.relative_to(folder)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in folder.rglob("*") if p.is_file() and not p.is_symlink() and "__pycache__" not in p.parts}


def held_out(round_: dict) -> list[str]:
    return round_["misplaced"] + round_["invented_env"] + (round_["syntax"] or [])


def repair(draft: Path, run_dir: Path, model: str, server: str, key: str, sampling: dict, limit: int,
           target: Path | None = None, feed_invented: bool = False) -> dict:
    task = json.loads((draft / "result.json").read_text())["task"]
    shutil.rmtree(run_dir, ignore_errors=True)
    (run_dir / "home").mkdir(parents=True)
    workspace = run_dir / "ws"
    shutil.copytree(draft / "ws", workspace, symlinks=True)
    run.sanitise(workspace)
    output = workspace / f"output/task-{task:02d}"
    output.mkdir(parents=True, exist_ok=True)
    packet = (workspace / "PACKET.md").read_text()
    tool = TOOLS["claude"]
    tool.setup(run_dir / "home", model, sampling["max_tokens"])
    run.add_loop_guard(run_dir / "home")
    before = run.check(output, task, run_dir / "check-0.txt", packet, target)
    files = hashes(output)
    with tempfile.TemporaryDirectory(prefix="hl-") as socket_dir:
        proxy = Proxy(f"{socket_dir}/model.sock", server, key, sampling).start()
        try:
            info = run.invoke(tool, run_dir, Path(socket_dir), model, review_prompt(task, before["fail"],
                              before["invented_env"] if feed_invented else []), False,
                              limit, run_dir / "tool-1.log")
            info.update(proxy.stats)
        finally:
            proxy.shutdown()
            proxy.server_close()
    run.sanitise(workspace)
    after = run.check(output, task, run_dir / "check-1.txt", packet, target)
    left = hashes(output)
    counted = run.guard_counts(run_dir / "home")
    result = {"draft": draft.name, "builder": draft.parent.name, "reviewer": model + ("+invented" if feed_invented else ""), "task": task,
              "before": before["fail"], "after": after["fail"],
              "resolved": sorted(set(before["fail"]) - set(after["fail"])),
              "introduced": sorted(set(after["fail"]) - set(before["fail"])),
              "held_out_before": held_out(before), "held_out_after": held_out(after),
              "files_changed": sorted(n for n in files if n in left and left[n] != files[n]),
              "files_removed": sorted(set(files) - set(left)), "files_added": sorted(set(left) - set(files)),
              "blocked_calls": counted.get("blocked", 0), "ended_turns": counted.get("stops", 0), "round": info}
    part = run_dir / "result.json.part"
    part.write_text(json.dumps(result, indent=1))
    part.rename(run_dir / "result.json")
    return result


def report(results: Path) -> str:
    rows = ["| Draft builder | Draft | Reviewer | FAIL before | FAIL after | Resolved | Introduced | Held-out before | "
            "Held-out after | Files changed/removed/added | Minutes | Requests | Guard blocked/ended |",
            "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    totals: dict = {}
    for path in sorted(results.glob("repairs/*/*/*/result.json")):
        r = json.loads(path.read_text())
        minutes = round(r["round"]["seconds"] / 60)
        rows.append(f"| {r['builder']} | {r['draft']} | {r['reviewer']} | {len(r['before'])} | {len(r['after'])} | "
                    f"{len(r['resolved'])} | {len(r['introduced'])} | {len(r['held_out_before'])} | "
                    f"{len(r['held_out_after'])} | {len(r['files_changed'])}/{len(r['files_removed'])}/"
                    f"{len(r['files_added'])} | {minutes}{'' if r['round']['exit'] is not None else ' (timeout)'} | "
                    f"{r['round']['requests']} | {r['blocked_calls']}/{r['ended_turns']} |")
        for label in (r["builder"], "all drafts"):
            t = totals.setdefault((r["reviewer"], label), [0] * 7)
            for i, v in enumerate((1, not r["before"], not r["after"], len(r["before"]), len(r["after"]),
                                   len(r["introduced"]), len(r["held_out_after"]))):
                t[i] += v
    out = ["# Paired repair results", "",
           "| Reviewer | Drafts from | Repairs | No FAIL before | No FAIL after | FAILs before | FAILs after | "
           "Introduced | Held-out after |", "|---|---|---|---|---|---|---|---|---|"]
    out += [f"| {reviewer} | {label} | " + " | ".join(map(str, t)) + " |" for (reviewer, label), t in sorted(totals.items())]
    return "\n".join(out + ["", "## Every repair", ""] + rows) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("stage", choices=["build", "repair", "report"])
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--model")
    parser.add_argument("--profile", choices=sorted(PROFILES))
    parser.add_argument("--drafts", nargs="+", help="task:number")
    parser.add_argument("--limit", type=int, default=3600)
    parser.add_argument("--server")
    parser.add_argument("--ssh")
    parser.add_argument("--external", action="store_true")
    parser.add_argument("--feed-invented", action="store_true")
    parser.add_argument("--reference", type=Path, help="build: append this file to the packet")
    parser.add_argument("--instruction", type=Path, help="build: add this file's text to the builder's prompt")
    parser.add_argument("--prefill", type=Path, help="build: put these generated files in the output folder first")
    parser.add_argument("--vendor-docs", metavar="URL", help="build: offer the vendor documentation library at URL")
    parser.add_argument("--vendor-pages", type=Path, help="build: replace the return values of the pages in this file (arms/corrected-pages.json)")
    args = parser.parse_args()
    results = args.results.expanduser().resolve()
    if args.stage == "report":
        (results / "report.md").write_text(report(results))
        print(results / "report.md")
        return 0
    server, host = run.settings(results, args)
    target = json.loads((results / "server.json").read_text()).get("target")
    target = Path(target).expanduser().resolve() if target else None
    key = "none" if args.external else run.ssh(host, "cat /etc/llamacpp/api-key", 60).strip()
    sampling = PROFILES[args.profile]
    name = args.model
    if args.stage != "build" and (args.reference or args.instruction or args.vendor_docs or args.prefill or args.vendor_pages):
        raise SystemExit("--reference, --instruction, --prefill, --vendor-docs and --vendor-pages are for build")
    for file in ("reference", "instruction", "prefill", "vendor_pages"):
        if getattr(args, file):
            setattr(args, file, getattr(args, file).resolve(strict=True))

    if args.stage == "build":
        jobs = []
        for spec in args.drafts:
            task, number = map(int, spec.split(":"))
            jobs.append((results / "drafts" / name / f"task-{task:02d}-r{number}", task))
    else:
        drafts = sorted(p.parent for p in results.glob("drafts/*/*/result.json") if ".old-" not in p.parent.name)
        if args.feed_invented:
            drafts = [d for d in drafts if json.loads((d / "result.json").read_text())["rounds"][0]["invented_env"]]
        label = name + ("+invented" if args.feed_invented else "")
        jobs = [(results / "repairs" / label / d.parent.name / d.name, d) for d in drafts]

    for run_dir, job in jobs:
        if (run_dir / "result.json").is_file():
            continue
        if run_dir.exists():
            run_dir.rename(run_dir.with_name(f"{run_dir.name}.old-{time.time_ns()}"))
        if not args.external:
            run.load_model(host, name, [name], True)
        print(f"{time.strftime('%H:%M')} {args.stage} {name} {run_dir.parent.name}/{run_dir.name}", flush=True)
        if args.vendor_docs and (why := docsproxy.ready(docsproxy.Upstream(args.vendor_docs))):
            raise SystemExit(f"documentation library not usable, run not started: {why}")
        if args.stage == "build":
            build_args = argparse.Namespace(temperature=sampling["temperature"], reply_cap=sampling["max_tokens"],
                                            sampling=sampling, profile=args.profile, limit=args.limit, guide=None,
                                            loop_guard=True, max_rounds=1, target=target, reference=args.reference,
                                            instruction=args.instruction, vendor_docs=args.vendor_docs, prefill=args.prefill, vendor_pages=args.vendor_pages)
            r = run.one_run(run_dir, name, TOOLS["claude"], job, server, key, build_args)
            fails, requests = len(r["rounds"][0]["fail"]), r["rounds"][0]["requests"]
            line = f"{r['status']}: {fails} FAIL"
        else:
            r = repair(job, run_dir, name, server, key, sampling, args.limit, target, args.feed_invented)
            requests = r["round"]["requests"]
            line = f"{len(r['before'])} -> {len(r['after'])} FAIL, {len(r['introduced'])} introduced"
        if not args.external and run.loaded(host) != [name]:
            (run_dir / "result.json").rename(run_dir / "result.json.wrong-model")
            raise SystemExit(f"{name} was unloaded during the run; stopping")
        if requests == 0:
            (run_dir / "result.json").rename(run_dir / "result.json.no-requests")
            raise SystemExit(f"the tool never reached the model; see {run_dir}/tool-1.log")
        print(f"      {line}", flush=True)
        (results / "report.md").write_text(report(results))
    return 0


if __name__ == "__main__":
    sys.exit(main())
