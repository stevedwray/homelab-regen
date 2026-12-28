#!/usr/bin/env python3
"""Record the experimental configuration of the ladder, and check later that nothing in it has moved.

    python3 harness/freeze.py write  harness/experiment-config/ladder-config-1.json
    python3 harness/freeze.py verify harness/experiment-config/ladder-config-1.json     # exit 1 and a list if anything differs

A scored batch names the configuration it ran under. A change to any file below is a new configuration with a new number, not an edit of the
old one. `recorded` holds facts taken from run records that this script cannot check from the repository; it copies them, it does not verify them.
"""
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO), str(REPO / "harness")]

GROUPS = {
    "evaluator": ["ladder/accept_common.py", "ladder/accept_l1.py", "ladder/accept_l2.py", "ladder/accept_l3.py", "ladder/guest_level.py", "ladder/guest_l3.py", "ladder/synthetic.py", "ladder/requirements.py", "ladder/levels.py",
                  "validation/guest_run.py", "validation/run_candidate.py", "validation/acceptance.py"],
    "integrity_guard": ["harness/integrity.py"],
    "model_input": ["validation/feedback.py", "harness/autorepair.py", "harness/arms/research-l1.md", "harness/arms/research-l2.md", "harness/arms/research-l3.md", "docs/ladder/common.md",
                    "docs/ladder/level-1.md", "docs/ladder/level-2.md", "docs/ladder/level-3.md", "spec/ladder.pl", "packet.py", "ladder/build_packet.py"],
    "orchestration": ["harness/repair_batch.py", "harness/remote.py", "harness/repair_step.py", "harness/repair.py", "harness/run.py", "harness/profiles.py",
                      "harness/loop_guard.py", "harness/docsproxy.py", "harness/proxy.py", "harness/arms/run.sh", "harness/arms/repair-session.sh"],
    "tools_and_sandbox": ["harness/tools.py", "harness/sandbox.py", "harness/inside.py", "harness/capture.py"],
    "arms": ["harness/arms/research-l1-simple.md", "harness/arms/research-l2-simple.md", "harness/arms/research-l3-simple.md",
             "harness/arms/research-l1-fields.md", "harness/arms/research-l2-fields.md", "harness/arms/research-l3-fields.md", "harness/arms/corrected-pages.json"],
    "stage": ["harness/stage.py", "harness/experiment-config/phase-e-stage1.json", "harness/paired.py", "harness/select_pairs.py", "harness/experiment-config/phase-d-pairs.json"],
    "checker": ["ansible_yaml.py", "check.py", "analyse.py", "structure.py", "speclib.py", "harness/extra_checks.py", "harness/ansible_scan.py", "ladder/static.py", "validation/accommodate.py",
                "validation/synthetic_env.py"],
    "measures": ["harness/exact_values.py", "harness/complexity.py"],
    "decision_rules": ["docs/ladder/phase-a-plan-2026-12-27.md", "docs/ladder/phase-e-plan-2026-12-28.md", "docs/ladder/phase-d-design-2026-12-29.md", "docs/evaluator-versions-and-classification.md"],
    "calibration": ["ladder/controls/l1.json", "ladder/controls/l2.json", "ladder/controls/l3.json", "ladder/controls.py", "ladder/gates.py"],
}
PROFILE = "flash-nothink-gufo"
TASKS = (31, 32, 33)


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def current() -> dict:
    import autorepair
    import complexity
    import exact_values
    import integrity
    from ladder.accept_common import EVALUATOR_VERSION
    from profiles import PROFILES
    serve = re.search(r"gufo serve .*?(?= > )", (REPO / "harness/arms/run.sh").read_text())
    return {
        "versions": {"evaluator": EVALUATOR_VERSION, "integrity_guard": integrity.GUARD_VERSION, "exact_values": exact_values.VERSION, "complexity": complexity.VERSION},
        "sampling": {"profile": PROFILE, **PROFILES[PROFILE]},
        "serving_command": serve.group(0) if serve else None,
        "repair_prompt_sha256": sha(autorepair.REPAIR_PROMPT.encode()),
        "packet_sha256": {str(t): sha(subprocess.run([sys.executable, "packet.py", str(t)], cwd=REPO, capture_output=True, check=True).stdout) for t in TASKS},
        "files": {g: {f: sha((REPO / f).read_bytes()) for f in files} for g, files in GROUPS.items()},
    }


def flat(d: dict, prefix: str = "") -> dict:
    out = {}
    for k, v in d.items():
        out.update(flat(v, f"{prefix}{k} > ") if isinstance(v, dict) else {prefix + k: v})
    return out


def differences(frozen: dict, now: dict) -> list[str]:
    """Judged on what the frozen configuration recorded: a file or level added since is not a change to it."""
    a, b = flat(frozen), flat(now)
    return [f"{k}: frozen {a.get(k)!r}, now {b.get(k)!r}" for k in sorted(a) if a.get(k) != b.get(k)]


def main() -> int:
    if len(sys.argv) != 3 or sys.argv[1] not in ("write", "verify"):
        print(__doc__, file=sys.stderr)
        return 2
    path = Path(sys.argv[2])
    if sys.argv[1] == "write":
        if path.exists():
            print(f"{path} exists; a frozen configuration is not overwritten, use a new number", file=sys.stderr)
            return 1
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"name": path.stem, "recorded": {}, "checked": current()}, indent=1) + "\n")
        print(f"wrote {path}")
        return 0
    found = differences(json.loads(path.read_text())["checked"], current())
    print("\n".join(found) if found else f"{path.stem}: unchanged")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
