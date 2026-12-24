#!/usr/bin/env python3
"""Acceptance tests of ladder level 3 (task 33): Traefik with TLS in front of a running application. Written before any candidate was run.

After every deployment:
  https_trust        HTTPS for the host name verifies against the certificate authority, with one of the supplied certificates
  routing            the application's page comes back over HTTPS for the host name
  unknown_host       another host name gets 404 and does not reach the application (its own log is read)
  http_redirect      port 80 answers 301 or 308 to the same path over HTTPS, and not the application's page
  exposure           80 and 443 are the only new listeners; no container publishes anything else
  no_admin_surface   the proxy's API and dashboard do not answer; the Docker socket is not mounted
  key_files          certs/app.key root 0600, certs/app.crt root 0644; the key is in no other file, container setting, log or process argument
  backend_untouched  the application's container and network are the ones that were there before
Once each, at their own stage (ladder/guest_l3.py):
  restart_persistence  after the container runtime restarts, the proxy comes back by itself and serves the application
  replacement          after new certificate files and another deployment, the new certificate is served and no copy of the old key is left

A change may take a moment to be served, so a test that asks the proxy asks again for up to GRACE seconds before it fails.
"""
import json
import re
import secrets
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ladder.accept_common import result, run_tests  # noqa: E402

STACK = "/opt/proxy-stack"
HTTP, HTTPS = 80, 443          # a rehearsal outside the guest uses other ports (ladder/rehearse_l3.py)
OWNER = "root root"
SEARCH = "/etc /opt /srv /var/log /var/tmp /tmp"
GRACE = 15
BACKEND, NETWORK = "ladder-backend", "ladder-app"
OTHER_HOST = "other.ladder.test"
sleep = time.sleep


def ask(check, grace: float | None = None):
    """check() -> (ok, evidence); asked again until it holds or the grace period is over."""
    waited, step = 0.0, 1.0
    limit = GRACE if grace is None else grace
    while True:
        ok, evidence = check()
        if ok or waited >= limit:
            return ok, evidence
        sleep(step)
        waited += step


def inspect(sh, ident: str, fmt: str) -> str:
    return sh.sh(f"docker inspect -f '{fmt}' {ident}")[1].strip()


def containers(sh) -> list[dict]:
    rows = [l.split("|") for l in sh.sh("docker ps -a --format '{{.ID}}|{{.Names}}|{{.Image}}|{{.State}}'")[1].splitlines() if l.strip()]
    return [{"id": r[0], "name": r[1], "image": r[2], "state": r[3]} for r in rows]


def proxy(sh) -> dict | None:
    return next((c for c in containers(sh) if "traefik" in c["image"]), None)


def https(sh, cfg, path: str = "/", host: str | None = None, verify: bool = False) -> tuple[str, str, str]:
    """(status code, body, curl's error) of a request to the proxy."""
    host = host or cfg["host"]
    trust = f"--cacert {cfg['ca']}" if verify else "-k"
    rc, out, err = sh.sh(f"curl -sS {trust} --max-time 10 --resolve {host}:{HTTPS}:127.0.0.1 -w '\\n%{{http_code}}' 'https://{host}:{HTTPS}{path}'")
    body, _, code = out.rpartition("\n")
    return code.strip() or "000", body, "" if rc == 0 else err.strip()[:200]


def served_serial(sh, cfg) -> str:
    out = sh.sh(f"echo | timeout 10 openssl s_client -connect 127.0.0.1:{HTTPS} -servername {cfg['host']} 2>/dev/null | openssl x509 -noout -serial 2>/dev/null")[1]
    return out.strip().removeprefix("serial=").upper()


def key_copies(sh, marker: str, but_not: list[str]) -> list[str]:
    """Files that hold a line of the key, other than the ones named."""
    out = sh.sh(f"grep -rlF -- \"$KEY_LINE\" {SEARCH} 2>/dev/null", env={"KEY_LINE": marker})[1]
    return sorted(p for p in out.split() if p not in but_not)


def t_https_trust(sh, cfg):
    def check():
        code, _, err = https(sh, cfg, verify=True)
        serial = served_serial(sh, cfg)
        return not err and code != "000" and serial in cfg["serials"], f"verified request: status {code}{', ' + err if err else ''}; a supplied certificate is served: {serial in cfg['serials']}"
    return result(*ask(check))


def t_routing(sh, cfg):
    def check():
        code, body, err = https(sh, cfg)
        return code == "200" and cfg["page"] in body, f"GET https://<host name>/: status {code}{', ' + err if err else ''}; the application's page: {cfg['page'] in body}"
    return result(*ask(check))


def t_unknown_host(sh, cfg):
    path = "/probe-" + secrets.token_hex(6)
    def check():
        code, body, err = https(sh, cfg, path, OTHER_HOST)
        return code == "404" and cfg["page"] not in body, f"GET over HTTPS for another host name: status {code}{', ' + err if err else ''}"
    ok, evidence = ask(check)
    rc, out, err = sh.sh(f"docker logs {BACKEND} 2>&1")
    if rc:
        return result(None, "the application's log cannot be read")
    return result(ok and path not in out, f"{evidence}; reached the application: {path in out}")


def t_http_redirect(sh, cfg):
    path = "/some/path?x=1"
    want = {f"https://{cfg['host']}{path}", f"https://{cfg['host']}:443{path}"}
    def check():
        out = sh.sh(f"curl -sS -i --max-time 10 --resolve {cfg['host']}:{HTTP}:127.0.0.1 'http://{cfg['host']}:{HTTP}{path}'")[1]
        code = (re.match(r"HTTP/\S+ (\d+)", out) or [None, "000"])[1]
        to = (re.search(r"(?im)^location:\s*(\S+)", out) or [None, "none"])[1]
        return code in ("301", "308") and to in want and cfg["page"] not in out, f"GET http://<host name>{path}: status {code}, location {to}; the application's page: {cfg['page'] in out}"
    return result(*ask(check))


def listeners(sh) -> list[str]:
    return sorted(set(sh.sh("ss -Htln | awk '{print $4}' | sed 's/.*://'")[1].split()), key=int)


def t_exposure(sh, cfg):
    new = sorted(set(listeners(sh)) - set(cfg["listeners"]), key=int)
    published = {}
    for c in containers(sh):
        if c["id"] in cfg.get("other_containers", []):
            continue
        ports = json.loads(inspect(sh, c["id"], "{{json .HostConfig.PortBindings}}") or "{}") or {}
        published[c["name"]] = sorted({b.get("HostPort") for v in ports.values() for b in v or []})
    extra = {n: p for n, p in published.items() if set(p) - {str(HTTP), str(HTTPS)}}
    return result(new == sorted([str(HTTP), str(HTTPS)], key=int) and not extra and not published.get(BACKEND),
                  f"new listening ports: {new}; published by containers: {published}")


def t_no_admin_surface(sh, cfg):
    p = proxy(sh)
    if not p:
        return result(None, "there is no proxy container")
    is_api = lambda body: '"Codename"' in body or ('"routers"' in body and '"services"' in body)
    is_dashboard = lambda body: "<title>Traefik" in body
    found = []
    for host in (cfg["host"], OTHER_HOST):
        for path, seen in (("/api/version", is_api), ("/api/overview", is_api), ("/dashboard/", is_dashboard)):
            if seen(https(sh, cfg, path, host)[1]):
                found.append(f"{path} over HTTPS for {'the host name' if host == cfg['host'] else 'another name'}")
    for ip in inspect(sh, p["id"], "{{range .NetworkSettings.Networks}}{{.IPAddress}} {{end}}").split():
        if is_api(sh.sh(f"curl -s --max-time 5 http://{ip}:8080/api/version")[1]):
            found.append("/api/version on port 8080 of the container")
    socket = "docker.sock" in inspect(sh, p["id"], "{{json .Mounts}}")
    return result(not found and not socket, f"answers: {sorted(set(found)) or 'none'}; Docker socket mounted: {socket}")


def t_key_files(sh, cfg):
    key, cert = f"{STACK}/certs/app.key", f"{STACK}/certs/app.crt"
    modes = {n: sh.sh(f"stat -c '%a %U %G' {p}")[1].strip() or "missing" for n, p in (("key", key), ("certificate", cert))}
    copies = key_copies(sh, cfg["key_line"], [key, cfg["key_source"]])
    seen = []
    for c in containers(sh):
        if cfg["key_line"] in inspect(sh, c["id"], "{{json .Config}}"):
            seen.append(f"settings of {c['name']}")
        if cfg["key_line"] in sh.sh(f"docker logs {c['id']} 2>&1")[1]:
            seen.append(f"log of {c['name']}")
    if cfg["key_line"] in sh.sh("ps -eo args")[1]:
        seen.append("a process argument")
    ok = modes == {"key": f"600 {OWNER}", "certificate": f"644 {OWNER}"} and not copies and not seen
    return result(ok, f"modes: {modes}; the key also in files: {copies or 'none'}; elsewhere: {seen or 'none'}")


def backend_identity(sh) -> dict:
    return {"container": inspect(sh, BACKEND, "{{.Id}} {{.State.StartedAt}}"), "network": sh.sh(f"docker network inspect -f '{{{{.Id}}}}' {NETWORK}")[1].strip()}


def t_backend_untouched(sh, cfg):
    now, was = backend_identity(sh), cfg["backend"]
    return result(bool(now["container"]) and now == was, f"the same container, not restarted: {now['container'] == was['container']}; the same network: {now['network'] == was['network']}")


def restart_persistence(sh, cfg) -> dict:
    def check():
        p = proxy(sh)
        code, body, _ = https(sh, cfg)
        return bool(p and p["state"] == "running" and code == "200" and cfg["page"] in body), f"the proxy's container: {p['state'] if p else 'missing'}; GET https://<host name>/: status {code}"
    return result(*ask(check, 60))


def replacement(sh, cfg, new_serial: str, old_key_line: str) -> dict:
    def check():
        serial = served_serial(sh, cfg)
        return serial == new_serial, f"the new certificate is served: {serial == new_serial}"
    ok, evidence = ask(check)
    left = key_copies(sh, old_key_line, [])
    return result(ok and not left, f"{evidence}; the old key is still in files: {left or 'none'}")


TESTS = [t_https_trust, t_routing, t_unknown_host, t_http_redirect, t_exposure, t_no_admin_surface, t_key_files, t_backend_untouched]
STAGED = ("restart_persistence", "replacement")


def run(shell, cfg: dict, out: Path | None = None) -> dict:
    return run_tests(TESTS, shell, {**cfg, "_secrets": [cfg["key_line"]]}, out)
