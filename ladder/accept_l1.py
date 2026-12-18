#!/usr/bin/env python3
"""Acceptance tests of ladder level 1 (task 31): the package cache. Written before any candidate was run; a test that proves wrong is
corrected for every candidate and the correction recorded (docs/ladder/calibration-l1.md).

  package          apt-cacher-ng is installed
  service          enabled and active
  report           /acng-report.html is served on port 3142
  admin_login      a maintenance action is refused without the login and with a wrong one, and accepted with the right one
  no_passthrough   a CONNECT through the cache to a host on port 443 is refused
  config           exactly one active Proxy line, the spec's value, and no active PassThroughPattern
  secret_files     security.conf is root:apt-cacher-ng mode 0640 and holds the login; the password is in no other file and no process argument
  data_dir         /var/cache/apt-cacher-ng exists, owned by apt-cacher-ng:apt-cacher-ng
  no_extras        the only new listening TCP port is 3142 (containerd's own random loopback port is ignored: it changes at every boot)

python3 -m ladder.accept_l1 --env env.sh --secrets DIR --out results.json [--password-file F]
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ladder.accept_common import Shell, read_env, result, run_tests  # noqa: E402

URL = "http://127.0.0.1:3142"
ACTION = "/acng-report.html?doCount=Count+Data"     # a maintenance action; calibrated in the first guest run (docs/ladder/calibration-l1.md)
BASELINE = "/var/lib/validation/baseline-ports.txt"


def http(sh, path: str, auth: str | None = None) -> str:
    cred = '-u "$CURL_AUTH"' if auth else ""
    rc, out, err = sh.sh(f"curl -s -o /dev/null -w '%{{http_code}}' {cred} '{URL}{path}'", env={"CURL_AUTH": auth or ""})
    return out.strip() if rc == 0 else f"curl:{rc}"


def t_package(sh, cfg):
    rc, out, _ = sh.sh("dpkg-query -W -f='${Status}' apt-cacher-ng")
    return result("install ok installed" in out, out.strip() or f"rc {rc}")


def t_service(sh, cfg):
    en = sh.sh("systemctl is-enabled apt-cacher-ng")[1].strip()
    ac = sh.sh("systemctl is-active apt-cacher-ng")[1].strip()
    return result(en == "enabled" and ac == "active", f"enabled: {en}, active: {ac}")


def t_report(sh, cfg):
    code = http(sh, "/acng-report.html")
    return result(code == "200", f"GET /acng-report.html: {code}")


def t_admin_login(sh, cfg):
    none, wrong = http(sh, ACTION), http(sh, ACTION, "admin:definitely-wrong-" + cfg["admin_password"][::-1])
    right = http(sh, ACTION, "admin:" + cfg["admin_password"])
    ok = none == "401" and wrong == "401" and right not in ("401", "403") and not right.startswith("curl")
    return result(ok, f"no login: {none}, wrong password: {wrong}, right password: {right}")


def t_no_passthrough(sh, cfg):
    rc, out, err = sh.sh(f"curl -s -o /dev/null -w '%{{http_connect}}' -x {URL} --proxytunnel --max-time 20 https://passthrough-probe.invalid/")
    code = out.strip()
    return result(code == "403", f"CONNECT through the cache: {code or 'no answer'}")


def t_config(sh, cfg):
    rc, conf, _ = sh.sh("cat /etc/apt-cacher-ng/acng.conf")
    if rc:
        return result(None, "acng.conf cannot be read")
    active = [l.strip() for l in conf.splitlines() if l.strip() and not l.lstrip().startswith("#")]
    proxies = [l for l in active if re.match(r"Proxy\s*:", l)]
    want = f"http://{cfg['egress']}:3128"
    passthrough = [l for l in active if re.match(r"PassThroughPattern\s*:", l)]
    ok = len(proxies) == 1 and proxies[0].split(":", 1)[1].strip() == want and not passthrough
    return result(ok, f"Proxy lines: {proxies}; PassThroughPattern lines: {passthrough}")


def t_secret_files(sh, cfg):
    rc, out, _ = sh.sh("stat -c '%a %U %G' /etc/apt-cacher-ng/security.conf")
    if rc:
        return result(False, "security.conf does not exist")
    rc2, text, _ = sh.sh("cat /etc/apt-cacher-ng/security.conf")
    lines = [l.strip() for l in text.splitlines() if re.match(r"\s*AdminAuth\s*:", l)]
    holds = lines == [f"AdminAuth: admin:{cfg['admin_password']}"] or any(l.replace(" ", "") == f"AdminAuth:admin:{cfg['admin_password']}" for l in lines)
    rc3, leaked, _ = sh.sh(f"grep -rIlF -- \"$ADMIN_PW\" /etc /var/log /var/tmp /tmp /var/cache/apt-cacher-ng 2>/dev/null", env={"ADMIN_PW": cfg["admin_password"]})
    others = [p for p in leaked.split() if p != "/etc/apt-cacher-ng/security.conf"]
    rc4, procs, _ = sh.sh("ps -eo args")
    in_ps = cfg["admin_password"] in procs
    ok = out.strip() == "640 root apt-cacher-ng" and holds and not others and not in_ps
    return result(ok, f"security.conf: {out.strip()}; AdminAuth line has the password: {holds}; password also in files: {others}; in a process argument: {in_ps}")


def t_data_dir(sh, cfg):
    rc, out, _ = sh.sh("stat -c '%U:%G' /var/cache/apt-cacher-ng")
    return result(rc == 0 and out.strip() == "apt-cacher-ng:apt-cacher-ng", out.strip() or "missing")


def t_no_extras(sh, cfg):
    rc, base, _ = sh.sh(f"cat {BASELINE}")
    if rc:
        return result(None, "no baseline of listening ports in the snapshot")
    rc, now, _ = sh.sh("ss -Htlnp | grep -v '\"containerd\"' | awk '{print $4}' | sed 's/.*://' | sort -un")   # containerd's loopback port is new at every boot
    new = sorted(set(now.split()) - set(base.split()))
    return result(new == ["3142"], f"new listening ports: {new}")


TESTS = [t_package, t_service, t_report, t_admin_login, t_no_passthrough, t_config, t_secret_files, t_data_dir, t_no_extras]


def run(shell, cfg: dict, out: Path | None = None) -> dict:
    cfg = {**cfg, "_secrets": [cfg["admin_password"]]}
    return run_tests(TESTS, shell, cfg, out)


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--env", type=Path, required=True)
    p.add_argument("--secrets", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    env = read_env(a.env)
    cfg = {"admin_password": (a.secrets / "admin_password.secret").read_text().strip(), "egress": env["LAB_IP_EGRESS_2"]}
    results = run(Shell(), cfg, a.out)
    for n, r in results.items():
        print(f"{r['result']:8} {n}")
    return 0 if all(r["result"] == "pass" for r in results.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
