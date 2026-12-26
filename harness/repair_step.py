#!/usr/bin/env python3
"""Framework side of the workstation-orchestrated repair loop (harness/remote.py). One round, one model session. Not run yet.

    python3 harness/repair_step.py --round DIR --task 31|32|33 --model ID --profile NAME [--limit S] [--instruction in/INSTRUCTION.md]

Reads DIR/in/tree (the candidate), DIR/in/FEEDBACK.md and DIR/in/HISTORY.md; repairs it with the same function the local loop uses
(autorepair.make_model_repairer) against the Gufo server on this machine's loopback, which `arms/repair-session.sh start` has brought up;
writes DIR/out/tree, DIR/out/info.json and the session's small logs. It reads no guest address, key or credential and opens no connection
except to the local model server and the documentation library, as the draft runs do.
"""
import argparse
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))


def step(round_dir: Path, task: int, model: str, profile: str, limit: int, instruction: Path | None, repairer=None) -> dict:
    import autorepair
    from profiles import PROFILES
    if repairer is None:
        repairer = autorepair.make_model_repairer(model, "http://127.0.0.1:8090", "none", PROFILES[profile], limit,
                                                  "https://docs-rag.lab.gibbsgreatly.xyz/mcp", instruction, task)
    tree_in = round_dir / "in/tree"
    fb = (round_dir / "in/FEEDBACK.md").read_text()
    history = (round_dir / "in/HISTORY.md").read_text()
    output, info = repairer(round_dir, tree_in, fb, history, None)
    out = round_dir / "out"
    shutil.rmtree(out, ignore_errors=True)
    shutil.copytree(output, out / "tree", symlinks=True)
    (out / "info.json").write_text(json.dumps(info, indent=1, default=str))
    for name in ("tool.log", "docs-calls.jsonl", "requests.jsonl.gz"):
        if (round_dir / "session" / name).is_file():
            shutil.copy(round_dir / "session" / name, out / name)
    return info


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--round", type=Path, required=True)
    p.add_argument("--task", type=int, required=True, choices=[31, 32, 33])
    p.add_argument("--model", required=True)
    p.add_argument("--profile", required=True)
    p.add_argument("--limit", type=int, default=3600)
    p.add_argument("--instruction", type=Path)
    a = p.parse_args()
    rd = a.round.resolve(strict=True)
    instruction = (rd / a.instruction) if a.instruction and not a.instruction.is_absolute() else a.instruction
    step(rd, a.task, a.model, a.profile, a.limit, instruction)
    return 0


if __name__ == "__main__":
    sys.exit(main())
