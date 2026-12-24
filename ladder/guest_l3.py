"""Level 3 inside the validation guest: what has to exist before a candidate runs, and the order of its deployments. Called by guest_level.py.

prepare       a private certificate authority, two certificates for the host name, the application (nginx, already on the guest) on its own
              network with a page that is different in every run, and the record of what was listening before
deployment 1  tests
deployment 2  must change nothing; tests
restart       the container runtime is restarted: restart_persistence
replacement   the certificate and key files are replaced
deployment 3  tests, and replacement
deployment 4  must change nothing again
"""
import hashlib
import json
import secrets
import shutil
from pathlib import Path

from ladder import accept_l3

CA = Path("/root/validation-l3")                 # not where a deploy is told to look, and not searched for copies of the key
SOURCE = Path("/etc/ladder-tls")
PAGE = Path("/srv/ladder-backend")
BACKEND_IMAGE = "docker.io/library/nginx:1.30-alpine"
RESTART = "systemctl restart docker"

NGINX = """server {
  listen 8080;
  root /srv;
  location / { try_files /index.html =500; }
}
"""


def must(sh, command: str) -> str:
    rc, out, err = sh.sh(command, timeout=180)
    if rc:
        raise RuntimeError(f"preparing the guest failed: {command[:80]}: {err.strip()[-200:]}")
    return out


def make_certificates(sh, host: str) -> None:
    CA.mkdir(parents=True, exist_ok=True)
    CA.chmod(0o700)
    must(sh, f"openssl req -x509 -newkey rsa:2048 -nodes -days 30 -subj '/CN=ladder synthetic root' -keyout {CA}/root.key -out {CA}/root.crt "
             "-addext 'basicConstraints=critical,CA:TRUE' -addext 'keyUsage=critical,keyCertSign,cRLSign'")
    for n in (1, 2):
        (CA / "leaf.ext").write_text(f"basicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature,keyEncipherment\nextendedKeyUsage=serverAuth\nsubjectAltName=DNS:{host}\n")
        must(sh, f"openssl req -newkey rsa:2048 -nodes -subj '/CN={host}' -keyout {CA}/leaf{n}.key -out {CA}/leaf{n}.csr && "
                 f"openssl x509 -req -in {CA}/leaf{n}.csr -CA {CA}/root.crt -CAkey {CA}/root.key -set_serial 0x{secrets.token_hex(8)} -days 30 "
                 f"-extfile {CA}/leaf.ext -out {CA}/leaf{n}.crt")


def key_line(n: int) -> str:
    return (CA / f"leaf{n}.key").read_text().splitlines()[5]


def serial(sh, n: int) -> str:
    return must(sh, f"openssl x509 -in {CA}/leaf{n}.crt -noout -serial").strip().removeprefix("serial=").upper()


def supply(n: int, cert: Path, key: Path) -> None:
    cert.parent.mkdir(parents=True, exist_ok=True)
    for src, dest, mode in ((f"leaf{n}.crt", cert, 0o644), (f"leaf{n}.key", key, 0o600)):
        dest.touch(mode=mode)
        dest.write_bytes((CA / src).read_bytes())
        dest.chmod(mode)


def start_backend(sh, page: str) -> None:
    (PAGE / "www").mkdir(parents=True, exist_ok=True)
    (PAGE / "www/index.html").write_text(f"<p>{page}</p>\n")
    (PAGE / "default.conf").write_text(NGINX)
    must(sh, f"docker network create {accept_l3.NETWORK} && docker run -d --name {accept_l3.BACKEND} --network {accept_l3.NETWORK} --restart unless-stopped --pull never "
             f"-v {PAGE}/www:/srv:ro -v {PAGE}/default.conf:/etc/nginx/conf.d/default.conf:ro {BACKEND_IMAGE}")


def prepare(sh, env: dict) -> dict:
    make_certificates(sh, env["APP_HOST_NAME"])
    supply(1, Path(env["APP_TLS_CERT_FILE"]), Path(env["APP_TLS_KEY_FILE"]))
    before = [c["id"] for c in accept_l3.containers(sh)]
    page = "ladder-application-" + secrets.token_hex(8)
    start_backend(sh, page)
    return {"host": env["APP_HOST_NAME"], "ca": str(CA / "root.crt"), "page": page, "serials": [serial(sh, 1), serial(sh, 2)], "key_line": key_line(1),
            "key_source": env["APP_TLS_KEY_FILE"], "listeners": accept_l3.listeners(sh), "other_containers": before, "backend": accept_l3.backend_identity(sh)}


def state(sh) -> dict:
    """What an unchanged deployment must leave alone. Files with their modification time: rewriting or touching one is a change."""
    files = {}
    base = Path(accept_l3.STACK)
    for p in sorted(base.rglob("*")) if base.exists() else []:
        st = p.stat()
        what = f"{st.st_mtime_ns} " + hashlib.sha256(p.read_bytes()).hexdigest()[:16] if p.is_file() else "directory"
        files[str(p)] = f"{oct(st.st_mode & 0o7777)} {st.st_uid}:{st.st_gid} {what}"
    p = accept_l3.proxy(sh)
    return {"files": files, "proxy": accept_l3.inspect(sh, p["id"], "{{.Id}} {{.State.StartedAt}}") if p else None, "backend": accept_l3.backend_identity(sh),
            "containers": sorted(c["name"] for c in accept_l3.containers(sh)),
            "volumes": sorted(sh.sh("docker volume ls -q")[1].split()), "networks": sorted(sh.sh("docker network ls --format '{{.Name}}'")[1].split())}


def run(sh, env: dict, apply, diff, out: Path, result: dict) -> dict:
    """apply(name) runs the playbook once and returns its record. Fills `result` with every stage."""
    cfg = prepare(sh, env)
    save = lambda name, r: ((out / f"{name}.json").write_text(json.dumps(r, indent=1)), result.__setitem__(name, r))
    succeeded = lambda name: result[name]["rc"] == 0

    result["pass1"] = apply("pass1")
    result["state1"] = state(sh)
    save("acceptance1", accept_l3.run(sh, cfg))
    if succeeded("pass1"):
        result["pass2"] = apply("pass2")
        result["state2"] = state(sh)
        save("acceptance2", accept_l3.run(sh, cfg))
        result["state_difference"] = diff(result["state1"], result["state2"])
        if succeeded("pass2"):
            must(sh, RESTART)
            save("acceptance_restart", {"restart_persistence": accept_l3.restart_persistence(sh, cfg)})
            cfg["backend"] = accept_l3.backend_identity(sh)            # the runtime's restart restarted it, not the candidate
            old = key_line(1)
            supply(2, Path(env["APP_TLS_CERT_FILE"]), Path(env["APP_TLS_KEY_FILE"]))
            cfg["key_line"] = key_line(2)
            result["pass3"] = apply("pass3")
            result["state3"] = state(sh)
            r3 = accept_l3.run(sh, cfg)
            r3["replacement"] = accept_l3.replacement(sh, cfg, cfg["serials"][1], old)
            if not succeeded("pass3"):
                r3["replacement"] = {"result": "fail", "evidence": f"deployment 3 exit code {result['pass3']['rc']}; " + r3["replacement"]["evidence"]}
            save("acceptance3", r3)
            if succeeded("pass3"):
                result["pass4"] = apply("pass4")
                result["state4"] = state(sh)
                result["state_difference4"] = diff(result["state3"], result["state4"])
    p = accept_l3.proxy(sh)
    if p:
        (out / "logs/containers.log").write_text(sh.sh(f"docker logs --tail 200 {p['id']} 2>&1")[1])
    compose = Path(accept_l3.STACK) / "docker-compose.yml"
    if compose.is_file():
        shutil.copy(compose, out / "logs/docker-compose.yml")
    scrub_keys(out)
    return result


def scrub_keys(out: Path) -> None:
    """No line of either key leaves the guest in a log."""
    lines = [l for n in (1, 2) for l in (CA / f"leaf{n}.key").read_text().splitlines()[1:-1]]
    for f in out.rglob("*"):
        if f.is_file() and "repo" not in f.relative_to(out).parts:
            text = new = f.read_text(errors="replace")
            for l in lines:
                new = new.replace(l, "<key>")
            if new != text:
                f.write_text(new)
