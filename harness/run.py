"""Run builder tools against models on spec tasks, check the output, record the result. See harness/README.md.

python3 harness/run.py --models <id> [<id>...] --tools opencode aider --tasks 1 7 12 [--repeats 1]

A run that already has a result is skipped, so this can be stopped and started again.
"""
import argparse
import hashlib
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path[:0] = [str(HERE), str(REPO)]

import capture  # noqa: E402
import docsproxy  # noqa: E402
import extra_checks  # noqa: E402
import sandbox  # noqa: E402
from profiles import PROFILES  # noqa: E402
from proxy import Proxy  # noqa: E402
from speclib import TASKS  # noqa: E402
from tools import TOOLS  # noqa: E402

DEFAULT_RESULTS = Path.home() / "homelab-model-tests"


# ---------------- model server ----------------

def ssh(host: str, script: str, timeout: int) -> str:
    """Run script on the model host. Host "local": the harness is on that machine, so no ssh."""
    argv = ["bash", "-c", script] if host == "local" else ["ssh", host, script]
    run = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
    if run.returncode:
        raise SystemExit(f"ssh to the model host failed: {run.stderr.strip()[:300]}")
    return run.stdout


def loaded(host: str) -> list[str]:
    return [m.get("model") for m in json.loads(ssh(host, "curl -sf http://127.0.0.1:8099/running", 60)).get("running", [])]


def load_model(host: str, model: str, ours: list[str], unload_others: bool):
    """llama-swap holds one model at a time; asking it for a model swaps to it."""
    now = loaded(host)
    if now == [model]:
        return
    if not set(now) <= set(ours) and not unload_others:
        raise SystemExit(f"{', '.join(now)} is loaded and may be in use. Pass --unload-others to replace it.")
    body = shlex.quote(json.dumps({"model": model, "max_tokens": 1, "messages": [{"role": "user", "content": "hi"}]}))
    try:
        ssh(host, 'curl -sf --max-time 1500 -o /dev/null -H "Authorization: Bearer $(cat /etc/llamacpp/api-key)" '
                  f"-H 'Content-Type: application/json' -d {body} http://127.0.0.1:8099/v1/chat/completions", 1600)
    except SystemExit:
        raise SystemExit(f"the server could not load {model}: it answered with an error or not at all. Nothing is loaded "
                         "now. Look at the llama-swap log on the model host (journalctl -u llama-swap).")


# ---------------- one run ----------------

def add_loop_guard(home: Path):
    """Install loop_guard.py as a PreToolUse hook in the builder's Claude Code settings (home is /home/builder inside)."""
    folder = home / ".claude"
    folder.mkdir(exist_ok=True)
    shutil.copyfile(REPO / "harness/loop_guard.py", folder / "loop_guard.py")
    path = folder / "settings.json"
    settings_ = json.loads(path.read_text()) if path.is_file() else {}
    command = {"type": "command", "command": f"python3 {sandbox.HOME}/.claude/loop_guard.py"}
    hooks = settings_.setdefault("hooks", {})
    hooks["PreToolUse"] = [{"matcher": "*", "hooks": [command]}]
    hooks["UserPromptSubmit"] = [{"hooks": [command]}]
    path.write_text(json.dumps(settings_))


def sanitise(workspace: Path) -> list[str]:
    """Remove what could make the checker, outside the sandbox, read or run something: links, nested git folders."""
    removed = []
    for root, dirs, names in os.walk(workspace):
        for name in list(dirs) + names:
            path = Path(root) / name
            nested_git = name == ".git" and path != workspace / ".git"
            special = not path.is_symlink() and not path.is_dir() and not path.is_file()
            if path.is_symlink() or nested_git or special:
                removed.append(str(path.relative_to(workspace)))
                shutil.rmtree(path) if path.is_dir() and not path.is_symlink() else path.unlink()
                if name in dirs:
                    dirs.remove(name)
    return removed


def check(output: Path, task: int, report: Path, packet: str = "", target: Path | None = None) -> dict:
    output.mkdir(parents=True, exist_ok=True)
    run = subprocess.run([sys.executable, str(REPO / "check.py"), str(output), str(task)],
                         capture_output=True, text=True, timeout=600)
    report.write_text(run.stdout + run.stderr)
    if run.returncode not in (0, 1):
        raise RuntimeError(f"check.py failed: {run.stderr.strip()[-300:]}")
    lines = run.stdout.splitlines()
    # Recorded beside check.py's result, not folded into it: the fix round still sees only check.py's FAIL lines.
    extra = extra_checks.run_all(output, packet, target)
    with report.open("a") as f:
        f.write("\nEXTRA CHECKS (harness only, not given to the builder):\n")
        for name, found in extra.items():
            f.write(f"{name}: " + ("not run" if found is None else "none" if not found else "\n  " + "\n  ".join(found)) + "\n")
    return {"fail": [l[5:] for l in lines if l.startswith("FAIL ")],
            "not_checked": sum(l.startswith("NOT CHECKED ") for l in lines), **extra}


def stray(workspace: Path, task: int) -> list[str]:
    run = subprocess.run(["git", "-C", str(workspace), "-c", "core.fsmonitor=false", "-c", "core.hooksPath=/dev/null",
                          "status", "--porcelain", "--untracked-files=all"], capture_output=True, text=True, check=True)
    return [l[3:] for l in run.stdout.splitlines() if not l[3:].startswith(f"output/task-{task:02d}/")]


def add_reference(workspace: Path, reference: Path):
    """Append reference material to the packet and commit it, so that it is not seen as the builder's writing."""
    with (workspace / "PACKET.md").open("a") as f:
        f.write("\n---\n\n# Version-matched API reference\n\n" + reference.read_text())
    git = ["git", "-C", str(workspace), "-c", "user.name=packet", "-c", "user.email=packet@localhost",
           "-c", "core.hooksPath=/dev/null"]
    subprocess.run(git + ["commit", "-q", "-m", "reference", "PACKET.md"], check=True)


def add_prefill(workspace: Path, task: int, source: Path) -> dict:
    """Put files written by the deterministic generator into the builder's output folder and commit them, so that what the
    builder changes shows as a difference. NOT-GENERATED.md is not copied: its text goes into the packet instead.
    Returns {relative path: sha256} for the files placed."""
    target = workspace / f"output/task-{task:02d}"
    manifest = {}
    for path in sorted(source.rglob("*")):
        if path.is_file() and path.name != "NOT-GENERATED.md":
            rel = path.relative_to(source)
            (target / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target / rel)
            manifest[str(rel)] = hashlib.sha256(path.read_bytes()).hexdigest()
    left = (source / "NOT-GENERATED.md").read_text().strip() if (source / "NOT-GENERATED.md").is_file() else ""
    with (workspace / "PACKET.md").open("a") as f:
        f.write("\n---\n\n# Files already written for you\n\n"
                "These files were written from the spec by a program and are in output/task-%02d/ now. They are final: do not "
                "rewrite, rename, move or edit them, and do not write another copy. Read them: their names, ports, variables and "
                "records are the interfaces the files you write must match. If you think one is wrong, say so in GAPS.md; "
                "do not change it. They replace the matching entries of the list under \"Produce\".\n\n" % task
                + "\n".join(f"- {rel}" for rel in manifest) + "\n\nLeft for you to write:\n\n" + left + "\n")
    git = ["git", "-C", str(workspace), "-c", "user.name=packet", "-c", "user.email=packet@localhost",
           "-c", "core.hooksPath=/dev/null"]
    subprocess.run(git + ["add", "-f", "PACKET.md", f"output/task-{task:02d}"], check=True)
    subprocess.run(git + ["commit", "-q", "-m", "deterministic files"], check=True)
    return manifest


def prefill_report(output: Path, manifest: dict) -> dict:
    """What became of the generated files: unchanged, edited, or removed. Written files that are not in the manifest are the builder's."""
    changed, gone = [], []
    for rel, digest in manifest.items():
        path = output / rel
        if not path.is_file():
            gone.append(rel)
        elif hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            changed.append(rel)
    return {"placed": len(manifest), "unchanged": len(manifest) - len(changed) - len(gone), "modified": changed, "deleted": gone}


def invoke(tool, run_dir: Path, socket_dir: Path, model: str, prompt: str, again: bool, limit: int, log: Path) -> dict:
    cmd = sandbox.command(run_dir / "ws", run_dir / "home", socket_dir,
                          tool.argv(model, prompt, again), tool.extra_ro())
    # HARNESS_MEMORY_MAX (e.g. 8G): a builder's own runaway program is killed, not the model server with it.
    if ceiling := os.environ.get("HARNESS_MEMORY_MAX"):
        cmd = ["systemd-run", "--user", "--scope", "--quiet", "--collect",
               "-p", f"MemoryMax={ceiling}", "-p", "MemorySwapMax=0", "--"] + cmd
    started = time.monotonic()
    with log.open("w") as out:
        process = subprocess.Popen(cmd, stdout=out, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            status = process.wait(timeout=limit)
        except subprocess.TimeoutExpired:
            status = None
        finally:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
    return {"exit": status, "seconds": round(time.monotonic() - started)}


def guard_counts(home: Path) -> dict:
    state = home / ".claude/loop-guard.json"
    try:
        return json.loads(state.read_text())
    except (OSError, ValueError):                # a damaged count file must not end a sweep
        return {}


def recovery_prompt(task: int, fails: str) -> str:
    return (f"Read PACKET.md. An earlier attempt at this task was stopped before it finished. Its files are in "
            f"output/task-{task:02d}/: keep what is right, finish what is missing, and record anything you are unsure of "
            f"in GAPS.md. Write only inside output/task-{task:02d}/."
            + (f"\n\nA check of those files reported:\n{fails}" if fails else ""))


def one_run(run_dir: Path, model: str, tool, task: int, server: str, key: str, args) -> dict:
    run_dir.mkdir(parents=True)
    workspace = run_dir / "ws"
    (run_dir / "home").mkdir()
    subprocess.run([sys.executable, str(REPO / "packet.py"), str(task), "--workspace", str(workspace)],
                   check=True, capture_output=True)
    sampling = getattr(args, "sampling", None) or {"temperature": args.temperature, "max_tokens": args.reply_cap}
    reference, instruction = getattr(args, "reference", None), getattr(args, "instruction", None)
    docs_url, pages = getattr(args, "vendor_docs", None), getattr(args, "vendor_pages", None)
    if pages and not docs_url:
        raise SystemExit("corrected pages need the documentation library")
    if docs_url and tool.name != "claude":
        raise SystemExit("the documentation library is wired up for Claude Code only")
    if reference:
        add_reference(workspace, reference)
    prefill = getattr(args, "prefill", None)
    manifest = add_prefill(workspace, task, prefill) if prefill else None
    if docs_url:
        tool.setup(run_dir / "home", model, sampling["max_tokens"], docs=True)
    else:
        tool.setup(run_dir / "home", model, sampling["max_tokens"])
    guard = getattr(args, "loop_guard", False) and tool.name == "claude"
    if guard:
        add_loop_guard(run_dir / "home")
    output = workspace / f"output/task-{task:02d}"
    packet = (workspace / "PACKET.md").read_text()   # read now: the builder can write to its copy
    guide = getattr(args, "guide", None)
    if guide:
        shutil.copyfile(guide, workspace / "CLAUDE.md")
        with (workspace / ".git/info/exclude").open("a") as f:   # or check.py reports it as written by the builder
            f.write("\n/CLAUDE.md\n")
    result = {"model": model, "tool": tool.name, "tool_version": tool.version(), "task": task,
              "temperature": sampling["temperature"], "reply_cap": sampling["max_tokens"], "limit_s": args.limit,
              "profile": getattr(args, "profile", None), "sampling": sampling, "loop_guard": guard,
              "guide": guide.stem if guide else None,
              "guide_sha": hashlib.sha256(guide.read_bytes()).hexdigest()[:12] if guide else None,
              "reference_sha": hashlib.sha256(reference.read_bytes()).hexdigest()[:12] if reference else None,
              "instruction_sha": hashlib.sha256(instruction.read_bytes()).hexdigest()[:12] if instruction else None,
              "loop_guard_sha": hashlib.sha256((REPO / "harness/loop_guard.py").read_bytes()).hexdigest()[:12] if guard else None,
              "vendor_docs": docs_url, "vendor_pages_sha": hashlib.sha256(pages.read_bytes()).hexdigest()[:12] if pages else None, "prefill": str(prefill) if prefill else None,
              "spec_commit": subprocess.run(["git", "-C", str(REPO), "rev-parse", "--short", "HEAD"],
                                            capture_output=True, text=True).stdout.strip(),
              "started": time.strftime("%Y-%m-%d %H:%M:%S %z"), "rounds": [], "removed": [], "status": "done"}
    with tempfile.TemporaryDirectory(prefix="hl-") as socket_dir:
        docs = docsproxy.VendorDocs(docsproxy.Upstream(docs_url), run_dir / "docs-calls.jsonl",
                                    pages=json.loads(pages.read_text()) if pages else None) if docs_url else None
        proxy = Proxy(f"{socket_dir}/model.sock", server, key, sampling, docs=docs, capture=run_dir / capture.NAME).start()
        try:
            prompt = f"Read PACKET.md and do the task. Write only inside output/task-{task:02d}/."
            if instruction:
                prompt += "\n\n" + instruction.read_text().strip()
            fresh_recovery = getattr(args, "fresh_recovery", False) and tool.name == "claude"
            kind, limit_rounds, stops = "first", 2, 0
            number = 0
            while number < limit_rounds:
                number += 1
                before = dict(proxy.stats)
                info = invoke(tool, run_dir, Path(socket_dir), model, prompt, kind == "fix", args.limit,
                              run_dir / f"tool-{number}.log")
                info.update({k: proxy.stats[k] - before[k] for k in before})
                result["removed"] += sanitise(workspace)
                if output.is_dir():   # the next round changes these files, and a repair test needs them as they were
                    shutil.copytree(output, run_dir / f"output-{number}", symlinks=True)
                info.update(check(output, task, run_dir / f"check-{number}.txt", packet, getattr(args, "target", None)))
                now = guard_counts(run_dir / "home") if guard else {}
                info["kind"], info["ended_by_guard"] = kind, now.get("stops", 0) > stops
                stops = now.get("stops", 0)
                result["rounds"].append(info)
                looped = info["ended_by_guard"] or info["exit"] is None
                if info["exit"] is None:
                    result["status"] = "timeout"
                elif info["exit"] != 0 or info["requests"] == 0 or info["errors"] >= info["requests"]:
                    result["status"] = "error"
                else:
                    result["status"] = "done"
                if number >= getattr(args, "max_rounds", number + 1):
                    break
                if result["status"] == "error" or not info["fail"] or (result["status"] == "timeout" and not fresh_recovery):
                    break
                fails = "\n".join(f"FAIL {line}" for line in info["fail"])
                if fresh_recovery and looped:
                    # a new session: the loop history stays behind, the files carry the work over
                    kind, limit_rounds, prompt = "recovery", 3, recovery_prompt(task, fails)
                else:
                    kind, prompt = "fix", (f"The check of output/task-{task:02d}/ reported these failures. Fix them. "
                                           f"Write only inside output/task-{task:02d}/.\n\n" + fails)
        finally:
            proxy.shutdown()
            proxy.server_close()
    result["stray"] = stray(workspace, task)
    if manifest is not None:
        result["prefill_report"] = prefill_report(output, manifest)
    if guard:
        counted = guard_counts(run_dir / "home")
        result["blocked_calls"], result["ended_turns"] = counted.get("blocked", 0), counted.get("stops", 0)
    result["gaps_file"] = (output / "GAPS.md").is_file()
    result["files"] = sum(f.is_file() for f in output.rglob("*"))
    partial = run_dir / "result.json.part"
    partial.write_text(json.dumps(result, indent=1))
    partial.rename(run_dir / "result.json")
    return result


# ---------------- many runs ----------------

def extra_count(round_: dict) -> str:
    """Findings of the extra checks in one round; '-' for runs recorded before they existed."""
    if "invented_env" not in round_:
        return "-"
    return str(len(round_["misplaced"]) + len(round_["invented_env"]) + len(round_["syntax"] or []))


def summary(results: Path):
    """First attempt first, per task (counts are never summed across tasks), then every run."""
    first: dict = {}
    rows = ["| Model | Tool | Task | Run | Status | FAIL first | Extra first | FAIL after fix | Extra after fix | Files | Minutes | Tokens out | Cap hits |",
            "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for path in sorted(results.glob("runs/*/*/*/*/result.json")):
        r = json.loads(path.read_text())
        rounds = r["rounds"]
        model = r["model"] + (f" [{r['profile']}]" if r.get("profile") else "") + (f" +{r['guide']}" if r.get("guide") else "") + (" +loop-guard" if r.get("loop_guard") else "")
        after = len(rounds[-1]["fail"]) if rounds else "-"
        rows.append(f"| {model} | {r['tool']} | {r['task']} | {path.parent.name} | {r['status']} | "
                    f"{len(rounds[0]['fail']) if rounds else '-'} | {extra_count(rounds[0]) if rounds else '-'} | "
                    f"{after} | {extra_count(rounds[-1]) if rounds else '-'} | {r['files']} | "
                    f"{sum(x['seconds'] for x in rounds) / 60:.1f} | {sum(x['completion_tokens'] for x in rounds)} | "
                    f"{sum(x['cap_hits'] for x in rounds)} |")
        if ".old-" not in path.parent.name and rounds:
            cell = str(len(rounds[0]["fail"])) if r["status"] == "done" else r["status"]
            extra = extra_count(rounds[0])
            first.setdefault((model, r["tool"], r["task"]), []).append(cell if extra in ("-", "0") else f"{cell}+{extra}")
    top = ["# First attempt (no fix round)", "",
           "FAIL lines per repeat; `+n` is n findings of the extra checks. Runs without `+` recorded before 2026-12-13 did not have them.", "",
           "| Model | Tool | Task | Repeats |", "|---|---|---|---|"]
    top += [f"| {m} | {t} | {k} | {', '.join(v)} |" for (m, t, k), v in sorted(first.items())]
    (results / "summary.md").write_text("\n".join(top + ["", "# All runs", ""] + rows) + "\n")


def settings(results: Path, args) -> tuple[str, str]:
    """Server address and ssh host: arguments, or <results>/server.json. Never kept in the repository."""
    saved = results / "server.json"
    data = json.loads(saved.read_text()) if saved.is_file() else {}
    server, host = args.server or data.get("url"), args.ssh or data.get("ssh")
    if not server or not host:
        raise SystemExit(f'give --server and --ssh, or write {saved}: {{"url": "http://<host>:<port>", "ssh": "<host>"}}')
    return server, host


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--models", nargs="+", required=True, help="llama-swap entry ids")
    parser.add_argument("--tools", nargs="+", choices=sorted(TOOLS), default=sorted(TOOLS))
    parser.add_argument("--tasks", nargs="+", type=int, choices=sorted(TASKS), required=True)
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--results", type=Path, default=DEFAULT_RESULTS)
    parser.add_argument("--server")
    parser.add_argument("--ssh")
    parser.add_argument("--temperature", type=float, default=0.2)
    parser.add_argument("--reply-cap", type=int, default=32768)
    parser.add_argument("--limit", type=int, default=3600, help="seconds per tool invocation")
    parser.add_argument("--profile", choices=sorted(PROFILES), help="model-card settings from profiles.py instead of the common default")
    parser.add_argument("--unload-others", action="store_true")
    parser.add_argument("--external", action="store_true",
                        help="the server at --server was started by hand (for example Gufo): do not load or check models through llama-swap, send no key")
    parser.add_argument("--target", type=Path, help="target repository, for ansible-playbook --syntax-check (or 'target' in server.json)")
    parser.add_argument("--guide", type=Path, help="put this file in the workspace as CLAUDE.md (kept as a separate result set)")
    parser.add_argument("--loop-guard", action="store_true",
                        help="Claude Code only: refuse a call repeated too often (kept as a separate result set)")
    parser.add_argument("--fresh-recovery", action="store_true",
                        help="Claude Code only: after a loop (guard ended the turn, or time limit) continue in a new session")
    parser.add_argument("--retry-failed", action="store_true", help="redo runs recorded as error or timeout")
    args = parser.parse_args()
    results = args.results.expanduser().resolve()
    if results.is_relative_to(REPO):
        raise SystemExit("results go outside the repository")
    if args.guide:
        args.guide = args.guide.resolve(strict=True)
    args.sampling = PROFILES[args.profile] if args.profile else None
    server, host = settings(results, args)
    saved = results / "server.json"
    target = args.target or (json.loads(saved.read_text()).get("target") if saved.is_file() else None)
    args.target = Path(target).expanduser().resolve() if target else None
    if not args.target:
        print("no --target: the Ansible syntax check will not run", flush=True)
    key = "none" if args.external else ssh(host, "cat /etc/llamacpp/api-key", 60).strip()
    # model first, so that each is loaded once
    for model in args.models:
        for repeat in range(1, args.repeats + 1):
            for tool in args.tools:
                for task in args.tasks:
                    run_dir = results / "runs" / re.sub(r"[^\w.-]", "_", model + (f"__{args.profile}" if args.profile else "")
                                                            + (f"__{args.guide.stem}" if args.guide else "")
                                                            + ("__guard" if args.loop_guard else "")
                                                            + ("__fresh" if args.fresh_recovery else "")) / tool / f"task-{task:02d}" / f"r{repeat}"
                    done = run_dir / "result.json"
                    if done.is_file() and not (args.retry_failed and json.loads(done.read_text())["status"] != "done"):
                        continue
                    if run_dir.exists():
                        run_dir.rename(run_dir.with_name(f"{run_dir.name}.old-{time.time_ns()}"))
                    if not args.external:
                        load_model(host, model, args.models, args.unload_others)
                    print(f"{time.strftime('%H:%M')} {model} {tool} task {task} r{repeat}", flush=True)
                    r = one_run(run_dir, model, TOOLS[tool], task, server, key, args)
                    if not args.external and loaded(host) != [model]:
                        # the port serves whatever is loaded, so this run may have been answered by another model
                        r["status"] = "error"
                        r["note"] = "the model was no longer loaded after the run"
                        done.write_text(json.dumps(r, indent=1))
                        summary(results)
                        raise SystemExit(f"{model} was unloaded during the run; stopping")
                    print(f"      {r['status']}: failures {[len(x['fail']) for x in r['rounds']]}", flush=True)
                    summary(results)
                    if r["status"] == "error" and r["rounds"][0]["requests"] == 0:
                        raise SystemExit(f"the tool never reached the model; see {run_dir}/tool-1.log")
    summary(results)
    print(f"summary: {results / 'summary.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
