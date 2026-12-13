#!/usr/bin/env python3
"""Give the files of an unfinished run to a new session: does a fresh start finish what a loop left?

    python3 harness/recover.py <run folder> ... --results <folder> --profile <name>

The workspace is copied; the original run is not changed. One round, with the loop guard. Uses <results>/server.json.
"""
import argparse
import json
import shutil
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run  # noqa: E402
from profiles import PROFILES  # noqa: E402
from proxy import Proxy  # noqa: E402
from tools import TOOLS  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", nargs="+", type=Path)
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--profile", required=True, choices=sorted(PROFILES))
    parser.add_argument("--limit", type=int, default=3600)
    parser.add_argument("--server")
    parser.add_argument("--ssh")
    args = parser.parse_args()
    results = args.results.expanduser().resolve()
    server, host = run.settings(results, args)
    target = json.loads((results / "server.json").read_text()).get("target")
    target = Path(target).expanduser() if target else None
    key = run.ssh(host, "cat /etc/llamacpp/api-key", 60).strip()
    tool = TOOLS["claude"]
    for source in args.runs:
        source = source.expanduser().resolve()
        old = json.loads((source / "result.json").read_text())
        task, model = old["task"], old["model"]
        run_dir = results / "recover" / f"{source.parents[2].name}__task-{task:02d}__{source.name}"
        if (run_dir / "result.json").is_file():
            continue
        shutil.rmtree(run_dir, ignore_errors=True)
        (run_dir / "home").mkdir(parents=True)
        workspace = run_dir / "ws"
        shutil.copytree(source / "ws", workspace, symlinks=True)
        run.sanitise(workspace)
        output = workspace / f"output/task-{task:02d}"
        output.mkdir(parents=True, exist_ok=True)
        packet = (workspace / "PACKET.md").read_text()
        sampling = PROFILES[args.profile]
        tool.setup(run_dir / "home", model, sampling["max_tokens"])
        run.add_loop_guard(run_dir / "home")
        before = run.check(output, task, run_dir / "check-0.txt", packet, target)
        files = sum(f.is_file() for f in output.rglob("*"))
        prompt = run.recovery_prompt(task, "\n".join(f"FAIL {line}" for line in before["fail"]))
        print(f"{time.strftime('%H:%M')} recover task {task} from {source}", flush=True)
        run.load_model(host, model, [model], True)
        with tempfile.TemporaryDirectory(prefix="hl-") as socket_dir:
            proxy = Proxy(f"{socket_dir}/model.sock", server, key, sampling).start()
            try:
                info = run.invoke(tool, run_dir, Path(socket_dir), model, prompt, False, args.limit, run_dir / "tool-1.log")
                info.update(proxy.stats)
            finally:
                proxy.shutdown()
                proxy.server_close()
        run.sanitise(workspace)
        after = run.check(output, task, run_dir / "check-1.txt", packet, target)
        counted = run.guard_counts(run_dir / "home")
        result = {"from": str(source), "task": task, "model": model, "profile": args.profile,
                  "old_status": old["status"], "before": len(before["fail"]), "after": len(after["fail"]),
                  "files_before": files, "files_after": sum(f.is_file() for f in output.rglob("*")),
                  "blocked_calls": counted.get("blocked", 0), "ended_turns": counted.get("stops", 0), "round": info}
        (run_dir / "result.json").write_text(json.dumps(result, indent=1))
        print(f"      failures {result['before']} -> {result['after']}, exit {info['exit']}, {info['seconds']}s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
