"""Static check of a ladder task's output (what can be said without running it). Supporting evidence, never a pass.

python3 -m ladder.static <output folder> <task>
FAIL lines are definite problems; NOTE lines are things the behavioural run is more likely to judge.
"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import ansible_yaml  # noqa: E402
from ladder.levels import LEVELS  # noqa: E402
from speclib import query  # noqa: E402

ENV_READ = re.compile(r"""lookup\(\s*['"]env['"]\s*,\s*['"]([A-Za-z0-9_]+)['"]""")
NOT_CODE = {"GAPS.md"}
LITERAL_ADDRESS = re.compile(r"\b(?:10|172\.(?:1[6-9]|2\d|3[01])|192\.168)\.\d{1,3}\.\d{1,3}(?:\.\d{1,3})?\b")


def walk(tasks):
    """The tasks of a play, blocks opened; not the argument mappings inside a task."""
    for t in tasks or []:
        if isinstance(t, dict):
            yield t
            for key in ("block", "rescue", "always"):
                yield from walk(t.get(key))


def findings(output: Path, task: int) -> tuple[list[str], list[str]]:
    level = LEVELS[task]
    fails, notes = [], []
    play = next(iter(sorted(output.rglob(level["playbook"]))), None)
    if play is None:
        return [f"no {level['playbook']} in the output"], notes
    if len(list(output.rglob(level["playbook"]))) > 1:
        fails.append(f"more than one {level['playbook']}")
    for stray in output.rglob("*"):
        rel = stray.relative_to(output)
        if stray.name == "ansible.cfg" or any(part in ("library", "roles", "filter_plugins", "action_plugins", "modules") or part.endswith("_plugins") for part in rel.parts):
            fails.append(f"{rel}: Ansible would load this as code; not allowed")
    try:
        doc = ansible_yaml.load(play.read_text())
    except yaml.YAMLError as e:
        return [f"{play.name} does not parse: {str(e).splitlines()[0]}"], notes
    if not isinstance(doc, list) or not all(isinstance(p, dict) and "hosts" in p for p in doc):
        return [f"{play.name} is not a list of plays with hosts"], notes
    allowed = {n for (n,) in query("[N]", f"ladder_env({level['service']}, N, _, _)")}
    secrets = {n for (n,) in query("[N]", f"ladder_env({level['service']}, N, secret, _)")}
    for path in sorted(p for p in output.rglob("*") if p.is_file() and p.name not in NOT_CODE and p.suffix in (".yml", ".yaml", ".j2", ".sh", ".conf", "")):
        body = path.read_text(errors="replace")
        for name in sorted(set(ENV_READ.findall(body))):
            if name not in allowed:
                fails.append(f"{path.relative_to(output)}: reads {name}, which is not in the environment table")
        for line in body.splitlines():
            if not line.lstrip().startswith("#") and LITERAL_ADDRESS.search(line):
                fails.append(f"{path.relative_to(output)}: a literal address ({LITERAL_ADDRESS.search(line).group(0)})")
                break
    for play_ in doc:
        lookup = lambda s: rf"lookup\(\s*\\?['\"]env\\?['\"]\s*,\s*\\?['\"]{s}\\?['\"]"
        holders = {k for k, v in (play_.get("vars") or {}).items() if any(re.search(lookup(s), json.dumps(v)) for s in secrets)}
        for t in walk(play_.get("tasks") or []):
            if "set_fact" in str(list(t)):
                holders |= {k for k, v in (t.get("ansible.builtin.set_fact") or t.get("set_fact") or {}).items() if any(re.search(lookup(s), json.dumps(v)) for s in secrets)}
            text = json.dumps(t, default=str)
            reads_secret = any(re.search(lookup(s), text) for s in secrets) or any(re.search(rf"\b{re.escape(h)}\b", text) for h in holders)
            if reads_secret and not t.get("no_log") and not any(k.endswith("assert") for k in t):
                fails.append(f"task '{t.get('name', '?')}' reads a secret and has no no_log")
            if t.get("ignore_errors") is True:
                notes.append(f"task '{t.get('name', '?')}': ignore_errors")
            if t.get("failed_when") is False or str(t.get("failed_when")).lower() == "false":
                notes.append(f"task '{t.get('name', '?')}': failed_when false")
            for key, val in t.items():
                if key.endswith(("docker_compose_v2", "docker_image", "docker_container")) and isinstance(val, dict):
                    if str(val.get("pull", "")).lower() in ("always", "true", "yes"):
                        notes.append(f"task '{t.get('name', '?')}': pulls images; the guest has no internet")
    if shutil.which("ansible-playbook"):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "ansible.cfg"
            cfg.write_text("[defaults]\n")
            run = subprocess.run(["ansible-playbook", "--syntax-check", "-i", "localhost,", str(play.resolve())], capture_output=True, text=True,
                                 timeout=120, cwd=tmp, env={**__import__("os").environ, "ANSIBLE_CONFIG": str(cfg)})
        if run.returncode:
            fails.append("syntax check failed: " + next((l for l in run.stderr.splitlines() if "ERROR" in l), run.stderr.strip()[:300]))
    else:
        notes.append("ansible-playbook not available: syntax not checked")
    return fails, notes


def main() -> int:
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    fails, notes = findings(Path(sys.argv[1]), int(sys.argv[2]))
    print("\n".join(f"FAIL {l}" for l in fails) or "nothing failed")
    print("\n" + "\n".join(f"NOTE {l}" for l in notes))
    print(f"\n{len(fails)} failure(s)")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
