#!/usr/bin/env python3
"""Run one candidate (or the control) in the validation guest and bring the evidence home. Runs on the workstation.

run_candidate.py --control                                        proves the runner on the hand-written reference
run_candidate.py --approved --tree DRAFT/output-1 [--playbook REL] --id NAME [--also VAR ...]
                                                                  runs a generated candidate (needs the operator's approval)

Only ever touches the pve-test-vm guests: the SSH target is fixed below and refused if it appears in terraform/PRODUCTION_NODES.
Per run: restore snapshot clean-base of CT 921, copy the candidate in (the original is only read), make fresh synthetic credentials
(validation/synthetic_env.py: only the variables the spec defines, unless --also names more for a lenient second reading), run
guest_run.py, copy the results back to RESULTS/ID, and leave the guest as it is for inspection until the next run restores it.
"""
import argparse
import fcntl
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import accommodate  # noqa: E402
import synthetic_env  # noqa: E402

HOST, CT, SNAPSHOT = "root@pve-test-vm.gibbsgreatly.xyz", 921, "clean-base"
sys.path.insert(0, str(HERE.parent))
from ladder.levels import LEVELS  # noqa: E402
import ladder.synthetic  # noqa: E402
PRODUCTION = Path.home() / "git/proxmox-homelab/terraform/PRODUCTION_NODES"
RESULTS = Path.home() / "homelab-model-tests/validation/runs"


CT_DEFAULT = CT


def ssh(command: str, stdin: bytes | None = None, timeout: int = 3600) -> subprocess.CompletedProcess:
    return subprocess.run(["ssh", "-o", "BatchMode=yes", HOST, command], input=stdin, capture_output=True, timeout=timeout)


def guest(command: str, timeout: int = 3600) -> subprocess.CompletedProcess:
    return ssh(f"pct exec {CT} -- bash -c {json_quote(command)}", timeout=timeout)


def json_quote(s: str) -> str:
    return "'" + s.replace("'", "'\\''") + "'"


def refuse_production() -> None:
    nodes = [l.strip() for l in PRODUCTION.read_text().splitlines() if l.strip() and not l.lstrip().startswith("#")] if PRODUCTION.exists() else None
    if nodes is None:
        sys.exit("cannot read terraform/PRODUCTION_NODES: refusing to run")
    if "pve-test-vm" in nodes:
        sys.exit("pve-test-vm is listed as a production node: refusing to run")


def lock_guest(ct: int):
    """One run at a time per guest: a second run would roll the guest back under the first. Held until the returned file is closed (process end)."""
    f = open(Path(tempfile.gettempdir()) / f"validation-guest-{ct}.lock", "w")
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        f.close()
        sys.exit(f"guest {ct} is in use by another run: refusing to restore it")
    return f


def find_playbook(tree: Path) -> str:
    found = sorted(tree.rglob("deploy-authentik*.yml")) + sorted(tree.rglob("deploy-control.yml"))
    if len(found) != 1:
        sys.exit(f"expected exactly one playbook in {tree}, found {[str(f.relative_to(tree)) for f in found]}: pass --playbook")
    return str(found[0].relative_to(tree))


def find_ladder_playbook(tree: Path, level: dict) -> str:
    found = sorted(tree.rglob(level["playbook"]))
    if len(found) != 1:
        sys.exit(f"expected exactly one {level['playbook']} in {tree}, found {[str(f.relative_to(tree)) for f in found]}")
    return str(found[0].relative_to(tree))


def scrub(out: Path, envdir: Path) -> int:
    """Replace every synthetic secret value of this run, wherever a log or result file shows it, with <secret:NAME>."""
    values = {}
    for f in sorted(envdir.rglob("*")):
        if not f.is_file():
            continue
        text = f.read_text(errors="replace")
        if f.suffix == ".secret" or f.name.endswith(".secret"):
            values[f.name.removesuffix(".secret")] = text.strip()
        for m in __import__("re").finditer(r"^(?:export\s+)?([A-Z0-9_]*(?:PASSWORD|TOKEN|SECRET|KEY)[A-Z0-9_]*)=['\"]?([^'\"\n]+)['\"]?$", text, __import__("re").M):
            values[m[1]] = m[2]
    values = {k: v for k, v in values.items() if len(v) >= 8}
    count = 0
    for f in out.rglob("*"):
        if f.is_file() and f.suffix in (".log", ".json", ".txt", ".yml", ".yaml"):
            text = f.read_text(errors="replace")
            new = text
            for name, value in sorted(values.items(), key=lambda kv: -len(kv[1])):
                new = new.replace(value, f"<secret:{name}>")
            if new != text:
                f.write_text(new)
                count += 1
    return count


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--control", action="store_true")
    p.add_argument("--approved", action="store_true", help="the operator has approved running this generated candidate")
    p.add_argument("--tree", type=Path)
    p.add_argument("--playbook")
    p.add_argument("--id")
    p.add_argument("--also", nargs="*", default=[], help="extra variables for a lenient reading")
    p.add_argument("--settle", type=int, default=60)
    p.add_argument("--task", type=int, choices=sorted(LEVELS), help="a ladder task (31, 32, 33): its snapshot, environment, guest runner and tests")
    p.add_argument("--accommodate", action="store_true", help="apply validation/accommodate.py to the run's copy and record it")
    a = p.parse_args()
    if not a.control and not (a.approved and a.tree and a.id):
        sys.exit("a generated candidate needs --approved, --tree and --id")
    refuse_production()
    run_id = a.id or "control"
    work = Path(tempfile.mkdtemp(prefix="val-"))
    try:
        tree = work / "tree"
        if a.control:
            shutil.copytree(HERE / "control", tree)
            shutil.copytree(HERE / "calibration", tree / "calibration")
        else:
            shutil.copytree(a.tree, tree, symlinks=True)
        accommodations = accommodate.apply(tree) if a.accommodate and not a.control else []
        level = LEVELS[a.task] if a.task else None
        if level and level["ct"] is None:
            sys.exit(f"task {a.task} has no validation guest yet (ladder/levels.py)")
        snapshot = level["snapshot"] if level else SNAPSHOT
        global CT
        CT = level["ct"] if level else CT_DEFAULT      # level 1 has its own guest: a second snapshot on CT 921 would stop clean-base being restorable
        lock = lock_guest(CT)  # noqa: F841  (held to the end of the process)
        playbook = a.playbook or (find_ladder_playbook(tree, level) if level else find_playbook(tree))
        summary = (ladder.synthetic.build(level["service"], work / "env") if level
                   else synthetic_env.build("authentik", work / "env", "10.99.0.2", a.also))
        print("environment:", {k: (v if k != "defined_by_spec" else len(v)) for k, v in summary.items()})
        print("restoring", snapshot)
        r = ssh(f"pct stop {CT} 2>/dev/null; pct rollback {CT} {snapshot} && pct start {CT} && sleep 8")
        if r.returncode:
            sys.exit(r.stderr.decode()[-300:])
        shutil.make_archive(str(work / "in"), "tar", work, "tree")
        shutil.make_archive(str(work / "inenv"), "tar", work, "env")
        for name, dest in (("in.tar", f"/root/in-{run_id}.tar"), ("inenv.tar", f"/root/inenv-{run_id}.tar")):
            ssh(f"cat > /root/validation-stage/x.tar && pct push {CT} /root/validation-stage/x.tar {dest}", (work / name).read_bytes())
        vtar = work / "validation.tar"
        subprocess.run(["tar", "cf", str(vtar), "-C", str(HERE), "acceptance.py", "guest_run.py", "standins"], check=True)
        subprocess.run(["tar", "rf", str(vtar), "-C", str(HERE.parent), "ladder/__init__.py", "ladder/accept_common.py", "ladder/accept_l1.py",
                        "ladder/accept_l2.py", "ladder/accept_l3.py", "ladder/guest_l3.py", "ladder/guest_level.py"], check=True)
        ssh(f"cat > /root/validation-stage/x.tar && pct push {CT} /root/validation-stage/x.tar /root/validation.tar", vtar.read_bytes())
        guest(f"mkdir -p /root/validation /root/in/{run_id} && tar -C /root/validation -xf /root/validation.tar && "
              f"tar -C /root/in/{run_id} -xf /root/in-{run_id}.tar && tar -C /root/in/{run_id} -xf /root/inenv-{run_id}.tar")
        print("running", playbook)
        envdir = f"/root/in/{run_id}/env"
        # guest_run.py reads <secrets>/api_token.secret etc., exactly the files synthetic_env writes
        if level:
            r = guest(f"cd /root/validation && python3 -m ladder.guest_level --id {run_id} --task {a.task} --tree /root/in/{run_id}/tree "
                      f"--env {envdir}/env.sh --secrets {envdir}", timeout=3600)
        else:
            r = guest(f"python3 /root/validation/guest_run.py --id {run_id} --tree /root/in/{run_id}/tree --playbook {playbook} "
                      f"--env {envdir}/env.sh --secrets {envdir} --settle {a.settle}", timeout=5400)
        print(r.stdout.decode()[-1500:], r.stderr.decode()[-500:])
        out = RESULTS / run_id
        out.mkdir(parents=True, exist_ok=True)
        pull = ssh(f"pct exec {CT} -- tar -C /root/runs/{run_id} --exclude=repo -cf - .")
        subprocess.run(["tar", "-C", str(out), "-xf", "-"], input=pull.stdout, check=True)
        scrubbed = scrub(out, work / "env")      # synthetic values out of the logs, so feedback and archives carry none
        (out / "environment.json").write_text(json.dumps({**summary, "snapshot": snapshot, "playbook": playbook, "task": a.task,
                                                          "accommodations": accommodations, "secret_values_scrubbed": scrubbed}, indent=1))
        print("results:", out)
        return 0
    finally:
        shutil.rmtree(work, ignore_errors=True)       # the synthetic credentials existed only for this run


if __name__ == "__main__":
    sys.exit(main())
