#!/usr/bin/env python3
"""Workstation-orchestrated repair: only the model step runs on the Framework. Nothing here has been run against a model.

The repair loop (harness/autorepair.py) stays on the workstation. It runs each round in the validation guest, turns the evidence into diagnostics,
and calls a *repairer*: round_dir, tree_in, feedback, history -> (output tree, info). `make_remote_repairer` is that function with the model step
done on the Framework over an ssh command the operator supplies (for example the production-access wrapper for the Framework, with its approval):

  workstation -> Framework   one tar of the round's input: the candidate's tree, FEEDBACK.md and HISTORY.md. Nothing else: no guest address, key or
                             credential, no evaluator, no reference. The same isolation check as the local loop runs on the bundle first.
  Framework                  harness/repair_step.py repairs in a fresh session against the Gufo server that is already up on the Framework's own loopback
                             (harness/arms/repair-session.sh start|stop brings it up and restores the previous model).
  Framework -> workstation   one tar of the output tree, info.json and the session's small logs.

No port is opened and no tunnel is used: the only channel is the ssh command that already reaches the Framework.
`RemoteSession` is the start/stop of the Framework's model server around a whole loop; stop always runs.
"""
import json
import shlex
import shutil
import subprocess
import sys
import tarfile
import tempfile
from io import BytesIO
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import autorepair  # noqa: E402  (check_isolation, FORBIDDEN)

REMOTE_ROOT = "/home/steve/homelab-model-tests/framework/homelab-regen"


def tar_dir(root: Path) -> bytes:
    buf = BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tf:
        for p in sorted(root.rglob("*")):
            tf.add(p, arcname=str(p.relative_to(root)), recursive=False)
    return buf.getvalue()


def untar_to(data: bytes, dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    with tarfile.open(fileobj=BytesIO(data), mode="r") as tf:
        for m in tf.getmembers():
            target = (dest / m.name).resolve()
            if dest.resolve() not in target.parents and target != dest.resolve():
                raise RuntimeError(f"refusing archive member outside the destination: {m.name}")
            if not (m.isfile() or m.isdir()):
                raise RuntimeError(f"refusing archive member that is not a plain file or folder: {m.name}")
        tf.extractall(dest, filter="data")


def default_runner(argv: list[str], stdin: bytes | None = None, timeout: int = 7200) -> subprocess.CompletedProcess:
    return subprocess.run(argv, input=stdin, capture_output=True, timeout=timeout)


class RemoteSession:
    """Brings the Framework's model server up for a whole repair loop and always restores the previous model afterwards."""

    def __init__(self, ssh: list[str], runner=default_runner, root: str = REMOTE_ROOT):
        self.ssh, self.runner, self.root = ssh, runner, root

    def _run(self, verb: str) -> None:
        r = self.runner(self.ssh + [f"bash {shlex.quote(self.root)}/harness/arms/repair-session.sh {verb}"])
        if r.returncode:
            raise RuntimeError(f"repair-session {verb} failed: {r.stderr.decode(errors='replace')[-300:]}")

    def __enter__(self):
        try:
            self._run("start")
        except Exception:
            self._run("stop")          # a half-started session must still restore the previous model
            raise
        return self

    def __exit__(self, *exc):
        self._run("stop")
        return False


def make_remote_repairer(ssh: list[str], remote_base: str, task: int, model: str, profile: str, limit: int = 3600,
                         instruction: Path | None = None, runner=default_runner, root: str = REMOTE_ROOT):
    """Same signature and result as autorepair.make_model_repairer's function; the model step runs on the Framework."""
    def repairer(round_dir: Path, tree_in: Path, fb: str, history: str, _run: Path):
        stage = round_dir / "remote-in"
        shutil.rmtree(stage, ignore_errors=True)
        shutil.copytree(tree_in, stage / "in/tree", symlinks=True)
        (stage / "in/FEEDBACK.md").write_text(fb)
        (stage / "in/HISTORY.md").write_text(history)
        if instruction:
            shutil.copy(instruction, stage / "in/INSTRUCTION.md")
        bad = [p.name for p in stage.rglob("*") if p.name in autorepair.FORBIDDEN or p.is_symlink()]
        if bad:
            raise RuntimeError(f"isolation: forbidden names or links in the bundle: {bad}")
        remote_round = f"{remote_base.rstrip('/')}/{round_dir.parent.name}/{round_dir.name}"
        q = shlex.quote(remote_round)
        r = runner(ssh + [f"rm -rf {q} && mkdir -p {q} && tar -x -C {q}"], stdin=tar_dir(stage))
        if r.returncode:
            raise RuntimeError(f"sending the round failed: {r.stderr.decode(errors='replace')[-300:]}")
        step = (f"cd {shlex.quote(root)} && python3 harness/repair_step.py --round {q} --task {task} --model {shlex.quote(model)} "
                f"--profile {shlex.quote(profile)} --limit {limit}" + (" --instruction in/INSTRUCTION.md" if instruction else ""))
        r = runner(ssh + [step], timeout=limit + 600)
        if r.returncode:
            raise RuntimeError(f"the repair step failed: {r.stdout.decode(errors='replace')[-200:]} {r.stderr.decode(errors='replace')[-300:]}")
        r = runner(ssh + [f"tar -c -C {q}/out ."])
        if r.returncode:
            raise RuntimeError(f"fetching the result failed: {r.stderr.decode(errors='replace')[-300:]}")
        out = round_dir / "remote-out"
        shutil.rmtree(out, ignore_errors=True)
        untar_to(r.stdout, out)
        info = json.loads((out / "info.json").read_text())
        info["transport"] = "remote"
        return out / "tree", info
    return repairer
