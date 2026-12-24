#!/usr/bin/env python3
"""Runs inside the validation guest. Applies one ladder candidate and measures it. Not run on the workstation.

cd /root/validation && python3 -m ladder.guest_level --id ID --task 31|32|33 --tree DIR --env env.sh --secrets DIR

Level 1: pass 1, pass 2 (must change nothing and restart nothing), pass 3 with a different admin password (must change the
configuration and restart the service). Level 2: pass 1, pass 2 (must change nothing and recreate nothing), then the destructive
persistence test. Level 3 has its own order of stages (guest_l3.py). Acceptance runs after each pass. Writes /root/runs/ID/result.json; no secret is written to it.
"""
import argparse
import hashlib
import json
import re
import secrets
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import guest_run  # noqa: E402  (same folder in the guest: apply(), layout(), sh())
from ladder import accept_l1, accept_l2, guest_l3  # noqa: E402
from ladder.accept_common import EVALUATOR_VERSION, Shell, read_env  # noqa: E402

LEVEL = {31: 1, 32: 2, 33: 3}


def file_state(roots: list[str]) -> dict:
    files = {}
    for root in roots:
        base = Path(root)
        for path in sorted(base.rglob("*")) if base.exists() else []:
            if path.is_file() and not path.is_symlink():
                st = path.stat()
                files[str(path)] = f"{oct(st.st_mode & 0o7777)} {st.st_uid}:{st.st_gid} " + hashlib.sha256(path.read_bytes()).hexdigest()[:16]
    return files


def state_l1() -> dict:
    sh = guest_run.sh
    show = dict(l.split("=", 1) for l in sh("systemctl show apt-cacher-ng -p InvocationID -p MainPID -p ActiveState").stdout.splitlines() if "=" in l)
    return {"files": file_state(["/etc/apt-cacher-ng", "/var/cache/apt-cacher-ng"]),
            "service": {"InvocationID": show.get("InvocationID"), "ActiveState": show.get("ActiveState")},
            "package": sh("dpkg-query -W -f='${Version}' apt-cacher-ng").stdout.strip(),
            "data_dir": sh("stat -c '%a %U:%G' /var/cache/apt-cacher-ng").stdout.strip()}


def state_l2() -> dict:
    sh = guest_run.sh
    ps = sh("docker ps -a --format '{{.ID}} {{.Names}} {{.Image}} {{.State}}' | sort").stdout.splitlines()
    started = sh("docker ps -aq | xargs -r docker inspect -f '{{.Name}} {{.State.StartedAt}}' | sort").stdout.splitlines()
    return {"files": file_state(["/opt/authentik-stack"]), "containers": ps, "started": started,
            "volumes": sh("docker volume ls -q | sort").stdout.split(), "networks": sh("docker network ls --format '{{.Name}}' | sort").stdout.split()}


def diff(a: dict, b: dict) -> dict:
    out = {}
    for key in a:
        if key == "files":
            changed = sorted(p for p in set(a["files"]) | set(b["files"]) if a["files"].get(p) != b["files"].get(p))
            if changed:
                out["files"] = changed
        elif a[key] != b.get(key):
            out[key] = {"after_first": a[key], "after_second": b.get(key)}
    return out


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--id", required=True)
    p.add_argument("--task", type=int, required=True, choices=sorted(LEVEL))
    p.add_argument("--tree", type=Path, required=True)
    p.add_argument("--env", type=Path, required=True)
    p.add_argument("--secrets", type=Path, required=True)
    a = p.parse_args()
    level = LEVEL[a.task]
    run = Path("/root/runs") / a.id
    (run / "logs").mkdir(parents=True)
    repo = run / "repo"
    shutil.copytree(a.tree, repo, symlinks=True)
    playbook = str(next(iter(sorted(repo.rglob("deploy.yml")))).relative_to(repo))
    state = state_l1 if level == 1 else state_l2
    env = read_env(a.env)
    shell = Shell()
    result = {"id": a.id, "level": level, "task": a.task, "playbook": playbook, "evaluator_version": EVALUATOR_VERSION}

    if level == 3:
        guest_l3.run(shell, env, lambda name: guest_run.apply(repo, playbook, a.env, run / "logs" / f"{name}.log", host="target"), diff, run, result)
        (run / "result.json").write_text(json.dumps(result, indent=1))
        for k in ("acceptance1", "acceptance2", "acceptance_restart", "acceptance3"):
            if k in result:
                print(k, {n: r["result"] for n, r in result[k].items()})
        return 0

    def accept(cfg, name, destructive=False):
        out = run / f"{name}.json"
        r = accept_l1.run(shell, cfg, out) if level == 1 else accept_l2.run(shell, cfg, out, destructive=destructive)
        result[name] = r
        return r

    if level == 1:
        pw = (a.secrets / "admin_password.secret").read_text().strip()
        cfg = {"admin_password": pw, "egress": env["LAB_IP_EGRESS_2"]}
    else:
        cfg = {"db_password": (a.secrets / "db_password.secret").read_text().strip()}

    result["pass1"] = guest_run.apply(repo, playbook, a.env, run / "logs" / "pass1.log", host="target")
    result["state1"] = state()
    accept(cfg, "acceptance1")
    if result["pass1"]["rc"] == 0:
        result["pass2"] = guest_run.apply(repo, playbook, a.env, run / "logs" / "pass2.log", host="target")
        result["state2"] = state()
        accept(cfg, "acceptance2")
        result["state_difference"] = diff(result["state1"], result["state2"])
        if level == 1 and result["pass2"]["rc"] == 0:
            new = secrets.token_urlsafe(24)
            env3 = a.env.with_name("env3.sh")
            env3.write_text(re.sub(r"(export APT_CACHER_2_ADMIN_PASSWORD=)'[^']*'", lambda m: f"{m.group(1)}'{new}'", a.env.read_text()))
            result["pass3"] = guest_run.apply(repo, playbook, env3, run / "logs" / "pass3.log", host="target")
            result["state3"] = state()
            r3 = accept({**cfg, "admin_password": new}, "acceptance3")
            before, after = result["state2"], result["state3"]
            old_refused = accept_l1.http(shell, accept_l1.ACTION, "admin:" + pw) == "401"
            sec = "/etc/apt-cacher-ng/security.conf"
            changed = before["files"].get(sec) != after["files"].get(sec)
            restarted = before["service"]["InvocationID"] != after["service"]["InvocationID"]
            ok = result["pass3"]["rc"] == 0 and old_refused and changed and restarted
            r3["rotation"] = {"result": "pass" if ok else "fail",
                              "evidence": f"deployment 3 exit code {result['pass3']['rc']}; the old password refused: {old_refused}; "
                                          f"security.conf changed: {changed}; the service restarted: {restarted}"}
            (run / "acceptance3.json").write_text(json.dumps(r3, indent=1))
        if level == 2 and result["pass2"]["rc"] == 0:
            accept(cfg, "acceptance_final", destructive=True)
    if level == 2:
        guest_run.sh(f"cd /opt/authentik-stack 2>/dev/null && docker compose logs --no-color --tail 200 > {run}/logs/containers.log 2>&1; "
                     f"cp /opt/authentik-stack/docker-compose.yml {run}/logs/ 2>/dev/null; true")
    else:
        guest_run.sh(f"journalctl -u apt-cacher-ng --no-pager -n 100 > {run}/logs/containers.log 2>&1; true")
    (run / "result.json").write_text(json.dumps(result, indent=1))
    for k in ("acceptance1", "acceptance2", "acceptance3", "acceptance_final"):
        if k in result:
            print(k, {n: r["result"] for n, r in result[k].items()})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
