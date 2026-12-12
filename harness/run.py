"""Run builder tools against models on spec tasks, check the output, record the result. See harness/README.md.

python3 harness/run.py --models <id> [<id>...] --tools opencode aider --tasks 1 7 12 [--repeats 1]

A run that already has a result is skipped, so this can be stopped and started again.
"""
import argparse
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

import ansible_scan  # noqa: E402
import sandbox  # noqa: E402
from profiles import PROFILES  # noqa: E402
from proxy import Proxy  # noqa: E402
from speclib import TASKS  # noqa: E402
from tools import TOOLS  # noqa: E402

DEFAULT_RESULTS = Path.home() / "homelab-model-tests"


# ---------------- model server ----------------

def ssh(host: str, script: str, timeout: int) -> str:
    run = subprocess.run(["ssh", host, script], capture_output=True, text=True, timeout=timeout)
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


def check(output: Path, task: int, report: Path) -> dict:
    output.mkdir(parents=True, exist_ok=True)
    run = subprocess.run([sys.executable, str(REPO / "check.py"), str(output), str(task)],
                         capture_output=True, text=True, timeout=600)
    report.write_text(run.stdout + run.stderr)
    if run.returncode not in (0, 1):
        raise RuntimeError(f"check.py failed: {run.stderr.strip()[-300:]}")
    lines = run.stdout.splitlines()
    # Recorded beside check.py's result, not folded into it: the fix round still sees only check.py's FAIL lines.
    misplaced = ansible_scan.scan(output)
    if misplaced:
        with report.open("a") as f:
            f.write("\nANSIBLE SCAN (harness only, not given to the builder):\n" + "\n".join(misplaced) + "\n")
    return {"fail": [l[5:] for l in lines if l.startswith("FAIL ")],
            "not_checked": sum(l.startswith("NOT CHECKED ") for l in lines),
            "misplaced": misplaced}


def stray(workspace: Path, task: int) -> list[str]:
    run = subprocess.run(["git", "-C", str(workspace), "-c", "core.fsmonitor=false", "-c", "core.hooksPath=/dev/null",
                          "status", "--porcelain", "--untracked-files=all"], capture_output=True, text=True, check=True)
    return [l[3:] for l in run.stdout.splitlines() if not l[3:].startswith(f"output/task-{task:02d}/")]


def invoke(tool, run_dir: Path, socket_dir: Path, model: str, prompt: str, again: bool, limit: int, log: Path) -> dict:
    cmd = sandbox.command(run_dir / "ws", run_dir / "home", socket_dir,
                          tool.argv(model, prompt, again), tool.extra_ro())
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


def one_run(run_dir: Path, model: str, tool, task: int, server: str, key: str, args) -> dict:
    run_dir.mkdir(parents=True)
    workspace = run_dir / "ws"
    (run_dir / "home").mkdir()
    subprocess.run([sys.executable, str(REPO / "packet.py"), str(task), "--workspace", str(workspace)],
                   check=True, capture_output=True)
    sampling = getattr(args, "sampling", None) or {"temperature": args.temperature, "max_tokens": args.reply_cap}
    tool.setup(run_dir / "home", model, sampling["max_tokens"])
    output = workspace / f"output/task-{task:02d}"
    result = {"model": model, "tool": tool.name, "tool_version": tool.version(), "task": task,
              "temperature": sampling["temperature"], "reply_cap": sampling["max_tokens"], "limit_s": args.limit,
              "profile": getattr(args, "profile", None), "sampling": sampling,
              "spec_commit": subprocess.run(["git", "-C", str(REPO), "rev-parse", "--short", "HEAD"],
                                            capture_output=True, text=True).stdout.strip(),
              "started": time.strftime("%Y-%m-%d %H:%M:%S %z"), "rounds": [], "removed": [], "status": "done"}
    with tempfile.TemporaryDirectory(prefix="hl-") as socket_dir:
        proxy = Proxy(f"{socket_dir}/model.sock", server, key, sampling).start()
        try:
            prompt = f"Read PACKET.md and do the task. Write only inside output/task-{task:02d}/."
            for number in (1, 2):
                before = dict(proxy.stats)
                info = invoke(tool, run_dir, Path(socket_dir), model, prompt, number == 2, args.limit,
                              run_dir / f"tool-{number}.log")
                info.update({k: proxy.stats[k] - before[k] for k in before})
                result["removed"] += sanitise(workspace)
                info.update(check(output, task, run_dir / f"check-{number}.txt"))
                result["rounds"].append(info)
                if info["exit"] is None:
                    result["status"] = "timeout"
                elif info["exit"] != 0 or info["requests"] == 0 or info["errors"] >= info["requests"]:
                    result["status"] = "error"
                if result["status"] != "done" or not info["fail"]:
                    break
                prompt = (f"The check of output/task-{task:02d}/ reported these failures. Fix them. Write only inside "
                          f"output/task-{task:02d}/.\n\n" + "\n".join(f"FAIL {line}" for line in info["fail"]))
        finally:
            proxy.shutdown()
            proxy.server_close()
    result["stray"] = stray(workspace, task)
    result["gaps_file"] = (output / "GAPS.md").is_file()
    result["files"] = sum(f.is_file() for f in output.rglob("*"))
    partial = run_dir / "result.json.part"
    partial.write_text(json.dumps(result, indent=1))
    partial.rename(run_dir / "result.json")
    return result


# ---------------- many runs ----------------

def summary(results: Path):
    rows = ["| Model | Tool | Task | Run | Status | FAIL first | FAIL after fix | Misplaced | Files | Minutes | Tokens out | Cap hits |",
            "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for path in sorted(results.glob("runs/*/*/*/*/result.json")):
        r = json.loads(path.read_text())
        rounds = r["rounds"]
        after = len(rounds[-1]["fail"]) if rounds else "-"
        rows.append(f"| {r['model']}{' [' + r['profile'] + ']' if r.get('profile') else ''} | {r['tool']} | {r['task']} | {path.parent.name} | {r['status']} | "
                    f"{len(rounds[0]['fail']) if rounds else '-'} | {after} | "
                    f"{len(rounds[-1]['misplaced']) if rounds and 'misplaced' in rounds[-1] else '-'} | {r['files']} | "
                    f"{sum(x['seconds'] for x in rounds) / 60:.1f} | {sum(x['completion_tokens'] for x in rounds)} | "
                    f"{sum(x['cap_hits'] for x in rounds)} |")
    (results / "summary.md").write_text("\n".join(rows) + "\n")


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
    parser.add_argument("--retry-failed", action="store_true", help="redo runs recorded as error or timeout")
    args = parser.parse_args()
    results = args.results.expanduser().resolve()
    if results.is_relative_to(REPO):
        raise SystemExit("results go outside the repository")
    args.sampling = PROFILES[args.profile] if args.profile else None
    server, host = settings(results, args)
    key = "none" if args.external else ssh(host, "cat /etc/llamacpp/api-key", 60).strip()
    # model first, so that each is loaded once
    for model in args.models:
        for repeat in range(1, args.repeats + 1):
            for tool in args.tools:
                for task in args.tasks:
                    run_dir = results / "runs" / re.sub(r"[^\w.-]", "_", model + (f"__{args.profile}" if args.profile else "")) / tool / f"task-{task:02d}" / f"r{repeat}"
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
