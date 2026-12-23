"""Shared by the ladder's acceptance tests. They run inside the validation guest (python 3.13, no extra packages), ask questions and
change nothing, except the one named destructive test of level 2. Results are pass, fail or blocked (could not be asked), with evidence;
a secret is never put in the evidence."""
import json
import os
import subprocess
from pathlib import Path

EVALUATOR_VERSION = 2   # of the ladder's tests; the lab's acceptance.py has its own number. 1: level 1 `config` failed any active PassThroughPattern line in acng.conf and `no_passthrough` probed one arbitrary host; 2: both judge the effective configuration and the default hosts (docs/ladder/calibration-l1.md)


def result(ok: bool | None, evidence: str) -> dict:
    return {"result": "blocked" if ok is None else ("pass" if ok else "fail"), "evidence": evidence}


def scrub(text: str, secrets: list[str]) -> str:
    for s in secrets:
        if s and len(s) >= 4:
            text = text.replace(s, "<secret>")
    return text


class Shell:
    """Runs a command in the guest. Tests only ever use this, so a fake can stand in for the guest."""

    def sh(self, command: str, env: dict | None = None, timeout: int = 60) -> tuple[int, str, str]:
        try:
            run = subprocess.run(["bash", "-c", command], capture_output=True, text=True, timeout=timeout, env={**os.environ, **(env or {})})
        except subprocess.TimeoutExpired:
            return 124, "", "timeout"
        return run.returncode, run.stdout, run.stderr


def read_env(path: Path) -> dict:
    values = {}
    for line in path.read_text().splitlines():
        if line.startswith("export ") and "=" in line:
            k, v = line[7:].split("=", 1)
            values[k] = v.strip("'\"")
    return values


def run_tests(tests: list, shell, cfg: dict, out: Path | None = None) -> dict:
    results = {}
    secrets = cfg.get("_secrets", [])
    for fn in tests:
        try:
            r = fn(shell, cfg)
        except Exception as e:      # a test that cannot be asked is blocked, never a pass
            r = result(None, f"{type(e).__name__}: {e}")
        r["evidence"] = scrub(r["evidence"], secrets)
        results[fn.__name__.removeprefix("t_")] = r
    if out:
        out.write_text(json.dumps(results, indent=1))
    return results
