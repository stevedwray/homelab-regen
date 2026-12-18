#!/usr/bin/env python3
"""Runs inside the validation guest (CT 921, python 3.13, no network). Applies one candidate twice and measures it.

guest_run.py --id ID --tree DIR --playbook REL --env env.sh --secrets DIR [--settle 60]

DIR/REL is the candidate's output tree and the playbook inside it. Nothing in the tree is changed: it is copied first.
Per pass: ansible-playbook with the environment from env.sh, then the acceptance tests (after a settle wait, because the LDAP
outpost refreshes its cache when permissions change). The second pass is the idempotency reading: tasks reported changed, and
the difference between the state captured after each pass. Writes /root/runs/ID/result.json; secrets are never written to it.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

ANSIBLE = "/opt/ansible/bin/ansible-playbook"
COLLECTIONS = "/opt/ansible-collections"
CA = Path("/opt/validation-ca")
BASE = "https://127.0.0.1"


def sh(cmd: str, timeout: int = 120) -> subprocess.CompletedProcess:
    return subprocess.run(["bash", "-c", cmd], capture_output=True, text=True, timeout=timeout)


def make_ca() -> None:
    if (CA / "root.crt").exists():
        return
    CA.mkdir(parents=True, mode=0o700)
    sh(f'openssl req -x509 -newkey rsa:2048 -nodes -days 30 -subj "/CN=validation synthetic root" -keyout {CA}/root.key -out {CA}/root.crt '
       '-addext "basicConstraints=critical,CA:TRUE" -addext "keyUsage=critical,keyCertSign,cRLSign"')
    (CA / "root.key").chmod(0o600)


def layout(tree: Path, run: Path) -> Path:
    repo = run / "repo"
    shutil.copytree(tree, repo, symlinks=True)
    certs = repo / "certs"       # where the real repository keeps it (the lxc_base role reads ../../../../certs from the playbooks folder)
    certs.mkdir(parents=True, exist_ok=True)
    shutil.copy(CA / "root.crt", certs / "homelab-root.pve-lab.crt")
    return repo


def apply(repo: Path, playbook: str, env: Path, log: Path, host: str = "authentik-2") -> dict:
    inventory = repo / "inventory.ini"
    inventory.write_text(f"{host} ansible_host=10.99.0.2 ansible_connection=local ansible_python_interpreter=/opt/ansible/bin/python\n")
    started = time.time()
    cmd = (f"set -a; . {env}; set +a; cd {repo}; export LC_ALL=C.UTF-8 ANSIBLE_COLLECTIONS_PATH={COLLECTIONS} "
           f"ANSIBLE_ROLES_PATH=/root/validation/standins/roles ANSIBLE_NOCOLOR=1 ANSIBLE_FORCE_COLOR=0 "
           f"ANSIBLE_HOST_KEY_CHECKING=False; {ANSIBLE} -i {inventory} {playbook}")
    run = sh(cmd, timeout=2400)
    log.write_text(run.stdout + "\n--- stderr ---\n" + run.stderr)
    recap = re.findall(r"^(\S+)\s*: ok=(\d+)\s+changed=(\d+)\s+unreachable=(\d+)\s+failed=(\d+)", run.stdout, re.M)
    failed_task = re.findall(r"^(?:fatal|FAILED).*?\n", run.stdout, re.M)
    first = re.search(r"TASK \[([^\]]+)\][^\n]*\n(?:[^\n]*\n){0,3}?fatal:", run.stdout)
    return {"rc": run.returncode, "seconds": round(time.time() - started),
            "recap": [dict(zip(("host", "ok", "changed", "unreachable", "failed"), r[:1] + tuple(int(x) for x in r[1:]))) for r in recap],
            "first_failure_task": first.group(1) if first else None,
            "first_failure_message": (failed_task[0][:300] if failed_task else None)}


def api(token: str, path: str) -> dict:
    out = sh(f"curl -s --cacert {CA}/root.crt -H 'Authorization: Bearer {token}' '{BASE}/api/v3{path}'")
    try:
        return json.loads(out.stdout)
    except ValueError:
        return {}


def state(token: str) -> dict:
    """Facts that should not change when the same deployment is applied again. Secret files are hashed, never read out."""
    files = {}
    for root in ("/opt/authentik-stack", "/etc/lxc-tls"):
        for path in sorted(Path(root).rglob("*")) if Path(root).exists() else []:
            if path.is_file() and not path.is_symlink():
                st = path.stat()
                files[str(path)] = f"{oct(st.st_mode & 0o7777)} {st.st_uid}:{st.st_gid} " + hashlib.sha256(path.read_bytes()).hexdigest()[:16]
    ps = sh("docker ps -a --format '{{.Names}} {{.Image}} {{.State}}' | sort").stdout.splitlines()
    volumes = sh("docker volume ls -q | sort").stdout.split()
    counts = {n: api(token, p).get("pagination", {}).get("count") for n, p in (
        ("users", "/core/users/"), ("groups", "/core/groups/"), ("flows", "/flows/instances/"), ("stages", "/stages/all/"),
        ("bindings", "/flows/bindings/"), ("providers_ldap", "/providers/ldap/"), ("outposts", "/outposts/instances/"),
        ("applications", "/core/applications/"), ("roles", "/rbac/roles/"), ("keypairs", "/crypto/certificatekeypairs/"))}
    roles = Path("/var/lib/validation/roles.log")
    return {"containers": ps, "volumes": volumes, "files": files, "object_counts": counts,
            "roles_applied": [json.loads(l)["role"] for l in roles.read_text().splitlines()] if roles.exists() else []}


def acceptance(secrets: Path, out: Path) -> dict:
    cmd = (f"python3 /root/validation/acceptance.py --base {BASE} --token-file {secrets}/api_token.secret --ca {CA}/root.crt "
           f"--out {out} --ldap-url ldaps://127.0.0.1:6636 --operator-password-file {secrets}/operator_password.secret "
           f"--service-password-file {secrets}/ldap_password.secret")
    sh(cmd, timeout=600)
    return json.loads(out.read_text()) if out.exists() else {"all": {"result": "blocked", "evidence": "the acceptance run produced nothing"}}


def diff(a: dict, b: dict) -> dict:
    out = {}
    for key in ("containers", "volumes", "object_counts"):      # roles_applied is an append-only log of every pass, so it is recorded, not compared
        if a[key] != b[key]:
            out[key] = {"after_first": a[key], "after_second": b[key]}
    changed = sorted(p for p in set(a["files"]) | set(b["files"]) if a["files"].get(p) != b["files"].get(p))
    if changed:
        out["files"] = changed
    return out


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--id", required=True)
    p.add_argument("--tree", type=Path, required=True)
    p.add_argument("--playbook", required=True)
    p.add_argument("--env", type=Path, required=True)
    p.add_argument("--secrets", type=Path, required=True)
    p.add_argument("--settle", type=int, default=60)
    a = p.parse_args()
    run = Path("/root/runs") / a.id
    (run / "logs").mkdir(parents=True)
    make_ca()
    repo = layout(a.tree, run)
    token = (a.secrets / "api_token.secret").read_text().strip()
    import acceptance as _acceptance   # same folder in the guest
    result = {"id": a.id, "playbook": a.playbook, "evaluator_version": _acceptance.EVALUATOR_VERSION}
    result["pass1"] = apply(repo, a.playbook, a.env, run / "logs" / "pass1.log")
    time.sleep(a.settle if result["pass1"]["rc"] == 0 else 0)
    result["state1"] = state(token)
    result["acceptance1"] = acceptance(a.secrets, run / "acceptance1.json")
    if result["pass1"]["rc"] == 0:
        result["pass2"] = apply(repo, a.playbook, a.env, run / "logs" / "pass2.log")
        time.sleep(a.settle if result["pass2"]["rc"] == 0 else 0)
        result["state2"] = state(token)
        result["acceptance2"] = acceptance(a.secrets, run / "acceptance2.json")
        result["state_difference"] = diff(result["state1"], result["state2"])
    sh(f"cd /opt/authentik-stack 2>/dev/null && docker compose logs --no-color --tail 300 > {run}/logs/containers.log 2>&1; "
       f"cp /opt/authentik-stack/docker-compose.yml {run}/logs/ 2>/dev/null; true")
    (run / "result.json").write_text(json.dumps(result, indent=1))
    for k in ("acceptance1", "acceptance2"):
        if k in result:
            print(k, {n: r["result"] for n, r in result[k].items()})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
