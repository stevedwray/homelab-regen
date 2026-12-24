#!/usr/bin/env python3
"""Rehearse level 3 on a workstation, without the validation guest: the reference and every control, through the real acceptance tests and the
real order of stages, against real containers.

    python3 -m ladder.rehearse_l3 [--jobs 5] [--image TRAEFIK_IMAGE] [--backend PYTHON_IMAGE] [--only NAME ...] [--out DIR]

It is not the gate. What differs from the guest: high ports, a private folder instead of /opt, files owned by the user, whatever local Traefik
image is named, a stand-in backend, and instead of restarting the container runtime it ends the proxy's process, which the restart policy must
answer. Every name, port and folder belongs to one job, and only those are removed afterwards.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent / "validation")]
from ladder import accept_l3, controls, gates, guest_l3, guest_level  # noqa: E402
from ladder.accept_common import Shell  # noqa: E402

LISTS = ("docker ps -a", "docker volume ls", "docker network ls")


class JobShell(Shell):
    """Sees only this job's containers, networks and ports, so jobs can run side by side."""

    def __init__(self, tag: str, ports: set):
        self.tag, self.ports = tag, ports

    def sh(self, command, env=None, timeout=60):
        rc, out, err = super().sh(command, env, timeout)
        if command.startswith(LISTS):
            out = "\n".join(l for l in out.splitlines() if self.tag in l)
        elif command.startswith("ss -Htln"):
            out = "\n".join(l for l in out.splitlines() if l in self.ports)
        return rc, out, err


def job(name: str, n: int, image: str, backend_image: str, out: Path) -> dict:
    tag = f"rehearse{os.getpid()}"
    work = Path(tempfile.mkdtemp(prefix=f"l3-{name}-"))
    http, https, extra = (str(18000 + 10 * n + k) for k in (0, 1, 2))
    rename = lambda s: s.replace("proxy-stack", f"proxy-stack-{tag}").replace("ladder-backend", f"ladder-backend-{tag}").replace("ladder-app", f"ladder-app-{tag}")
    tree = controls.build(3, name, work / "tree") if name != "reference" else Path(shutil.copytree(controls.REFERENCE[3], work / "tree"))
    for f in tree.iterdir():
        s = rename(f.read_text()).replace("/opt/", f"{work}/opt/").replace("docker.io/library/traefik:v3.7.18", image)
        s = s.replace('"80:80"', f'"{http}:80"').replace('"443:443"', f'"{https}:443"').replace('"8080:8080"', f'"{extra}:8080"').replace("port: 443", f"port: {https}")
        f.write_text(re.sub(r"\n +(owner|group): root", "", s))
    (work / "opt").mkdir()
    logs = out / name
    shutil.rmtree(logs, ignore_errors=True)
    (logs / "logs").mkdir(parents=True)

    a, g = accept_l3, guest_l3
    a.STACK, a.HTTP, a.HTTPS, a.SEARCH = f"{work}/opt/proxy-stack-{tag}", int(http), int(https), f"{work}/opt {work}/etc"
    a.BACKEND, a.NETWORK, a.OWNER = f"ladder-backend-{tag}", f"ladder-app-{tag}", subprocess.run(["stat", "-c", "%U %G", str(work)], capture_output=True, text=True).stdout.strip()
    g.CA, g.PAGE = work / "ca", work / "page"
    shell = JobShell(tag, {http, https, extra})
    g.RESTART = f"docker exec $(docker ps -q --filter name=proxy-stack-{tag}) kill 1"

    def backend(sh, page):
        (g.PAGE / "www").mkdir(parents=True)
        (g.PAGE / "www/index.html").write_text(page)
        g.must(sh, f"docker network create {a.NETWORK} && docker run -d --name {a.BACKEND} --network {a.NETWORK} --pull never -v {g.PAGE}/www:/srv:ro "
                   f"--entrypoint python3 {backend_image} -u -m http.server 8080 -d /srv")
    g.start_backend = backend
    env = {"APP_HOST_NAME": "app.ladder.test", "APP_TLS_CERT_FILE": f"{work}/etc/app.crt", "APP_TLS_KEY_FILE": f"{work}/etc/app.key"}

    def apply(p):
        r = subprocess.run(["ansible-playbook", "-i", "target,", "-c", "local", "-e", f"ansible_python_interpreter={sys.executable}", str(tree / "deploy.yml")],
                           capture_output=True, text=True, timeout=300, cwd=work, env={**os.environ, **env, "ANSIBLE_NOCOLOR": "1", "LC_ALL": "C.UTF-8"})
        (logs / "logs" / f"{p}.log").write_text(r.stdout + "\n--- stderr ---\n" + r.stderr)
        m = re.search(r"^(\S+)\s*: ok=(\d+)\s+changed=(\d+)\s+unreachable=(\d+)\s+failed=(\d+)", r.stdout, re.M)
        return {"rc": r.returncode, "recap": [dict(zip(("host", "ok", "changed", "unreachable", "failed"), [m[1]] + [int(x) for x in m.groups()[1:]]))] if m else []}

    result = {"id": name, "level": 3, "task": 33, "rehearsal": True}
    try:
        g.run(shell, env, apply, guest_level.diff, logs, result)
    finally:
        ids = [c["id"] for c in a.containers(shell)]
        if ids:
            Shell().sh("docker rm -f " + " ".join(ids))
        Shell().sh(f"docker network rm {a.NETWORK}")
        shutil.rmtree(work, ignore_errors=True)
    (logs / "result.json").write_text(json.dumps(result, indent=1))
    return result


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--jobs", type=int, default=5)
    p.add_argument("--image", default="docker.io/library/traefik:v3.7.18")
    p.add_argument("--backend", required=True, help="a local image with python3")
    p.add_argument("--only", nargs="*")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--one", help=argparse.SUPPRESS)
    p.add_argument("--slot", type=int, default=0, help=argparse.SUPPRESS)
    a = p.parse_args()
    if a.one:
        job(a.one, a.slot, a.image, a.backend, a.out)
        return 0
    names = a.only or ["reference"] + [c["name"] for c in controls.CONTROLS[3]]

    def start(item):         # a process each: the acceptance module's settings are the job's own
        i, name = item
        r = subprocess.run([sys.executable, "-m", "ladder.rehearse_l3", "--one", name, "--slot", str(i), "--image", a.image, "--backend", a.backend, "--out", str(a.out.resolve())],
                           cwd=HERE.parent, capture_output=True, text=True)
        return name, r.stderr[-600:] if r.returncode else ""
    with ThreadPoolExecutor(a.jobs) as pool:
        errors = {n: e for n, e in pool.map(start, enumerate(names)) if e}
    ok = True
    for name in names:
        if name in errors:
            ok = False
            print(f"ERROR {name}: {errors[name]}")
            continue
        r = json.loads((a.out / name / "result.json").read_text())
        j = gates.judge_reference(r, 3) if name == "reference" else gates.judge_control(r, next(c for c in controls.CONTROLS[3] if c["name"] == name))
        ok = ok and j["holds"]
        print(f"{'holds' if j['holds'] else 'DOES NOT HOLD':14} {name:36} fails: {j['failing'] or 'none'}" + (f"  {j}" if not j["holds"] else ""))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
