"""Stage 0: each known-good output must pass check.py, in a workspace of its own like a real run.

python3 harness/baseline.py        check every output under harness/baseline/

An output that fails means either the output or the checker is wrong; a failing line the model also gets
is then a real mistake.
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
BASELINE = HERE / "baseline"
# the repository whose roles the playbooks name; without it they are not syntax-checked
TARGET = Path(os.environ.get("TARGET_REPOSITORY", Path.home() / "git/proxmox-homelab"))


def check_baseline(task: int) -> tuple[list[str], list[str]]:
    with tempfile.TemporaryDirectory() as tmp:
        workspace = Path(tmp) / "ws"
        subprocess.run([sys.executable, str(REPO / "packet.py"), str(task), "--workspace", str(workspace)],
                       check=True, capture_output=True)
        output = workspace / f"output/task-{task:02d}"
        shutil.rmtree(output)
        shutil.copytree(BASELINE / f"task-{task:02d}", output, symlinks=True)
        target = ["--target", str(TARGET)] if TARGET.is_dir() else []
        run = subprocess.run([sys.executable, str(REPO / "check.py"), str(output), str(task), *target],
                             capture_output=True, text=True, timeout=600)
    lines = run.stdout.splitlines()
    return ([l for l in lines if l.startswith("FAIL ")], [l for l in lines if l.startswith("NOT CHECKED ")])


def main() -> int:
    bad = 0
    for folder in sorted(BASELINE.glob("task-*")):
        task = int(folder.name.split("-")[1])
        failures, _ = check_baseline(task)
        print(f"task {task:02d}: {len(failures)} failure(s)")
        print("".join(f"  {line}\n" for line in failures), end="")
        bad += bool(failures)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
