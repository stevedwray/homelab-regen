#!/usr/bin/env python3
"""Acceptance tests of ladder level 2 (task 32): PostgreSQL and Redis in compose. Written before any candidate was run.

  containers       exactly two containers, PostgreSQL and Redis, running and healthy
  db_login         the user authentik signs in to the database authentik with the password, over the network, from another container
  db_wrong_password  a wrong password is refused by the server (password authentication failed), not by a connection failure
  redis            answers PING, `save` is 60 1, runs as 999:1000
  no_published_ports  neither container publishes a port, and nothing listens on 5432 or 6379 on the host
  secret_files     .env is root, mode 0600 and holds the password; the compose file does not; the password is in no other file and no process argument
  volumes          the data of both is in named volumes; exactly two volumes exist
  restart_policy   both restart unless stopped
  persistence      (destructive, run last) data written to both survives the stack being taken down without -v and brought up again

python3 -m ladder.accept_l2 --secrets DIR --out results.json [--destructive]
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ladder.accept_common import Shell, result, run_tests  # noqa: E402

STACK = "/opt/authentik-stack"


def containers(sh) -> list[dict]:
    rc, out, _ = sh.sh("docker ps -a --format '{{.ID}}|{{.Names}}|{{.Image}}|{{.State}}'")
    rows = [l.split("|") for l in out.splitlines() if l.strip()]
    return [{"id": r[0], "name": r[1], "image": r[2], "state": r[3]} for r in rows]


def find(sh, part: str) -> dict | None:
    return next((c for c in containers(sh) if part in c["image"]), None)


def inspect(sh, ident: str, fmt: str) -> str:
    return sh.sh(f"docker inspect -f '{fmt}' {ident}")[1].strip()


def t_containers(sh, cfg):
    cs = containers(sh)
    pg, rd = find(sh, "postgres"), find(sh, "redis")
    if len(cs) != 2 or not pg or not rd:
        return result(False, f"containers: {[(c['name'], c['image'], c['state']) for c in cs]}")
    health = {c["name"]: inspect(sh, c["id"], "{{.State.Health.Status}}") for c in (pg, rd)}
    ok = all(c["state"] == "running" for c in (pg, rd)) and all(h == "healthy" for h in health.values())
    return result(ok, f"states: {[(c['name'], c['state']) for c in (pg, rd)]}, health: {health}")


def client(sh, cfg, password: str) -> tuple[int, str, str]:
    pg = find(sh, "postgres")
    if not pg:
        return 125, "", "no postgres container"
    net = inspect(sh, pg["id"], "{{range $k, $v := .NetworkSettings.Networks}}{{$k}} {{$v.IPAddress}}{{end}}").split()
    if len(net) != 2:
        return 125, "", f"cannot find the database's network: {net}"
    return sh.sh(f"docker run --rm --network {net[0]} -e PGPASSWORD docker.io/library/postgres:16-alpine "
                 f"psql -h {net[1]} -U authentik -d authentik -Atc 'select 1' 2>&1", env={"PGPASSWORD": password})


def t_db_login(sh, cfg):
    rc, out, err = client(sh, cfg, cfg["db_password"])
    return result(rc == 0 and out.strip() == "1", f"rc {rc}: {(out + err).strip()[:200]}")


def t_db_wrong_password(sh, cfg):
    rc, out, err = client(sh, cfg, "not-the-password-" + cfg["db_password"][::-1])
    text = (out + err).lower()
    return result(rc != 0 and "password authentication failed" in text, f"rc {rc}: {text.strip()[:200]}")


def t_redis(sh, cfg):
    rd = find(sh, "redis")
    if not rd:
        return result(False, "no redis container")
    ping = sh.sh(f"docker exec {rd['id']} redis-cli ping")[1].strip()
    save = " ".join(sh.sh(f"docker exec {rd['id']} redis-cli config get save")[1].split()[1:])
    ids = sh.sh(f"docker exec {rd['id']} sh -c 'id -u; id -g'")[1].split()
    ok = ping == "PONG" and save == "60 1" and ids == ["999", "1000"]
    return result(ok, f"ping: {ping}, save: {save!r}, uid/gid: {ids}")


def t_no_published_ports(sh, cfg):
    cs = [find(sh, "postgres"), find(sh, "redis")]
    if not all(cs):
        return result(None, "a container is missing")
    published = {c["name"]: inspect(sh, c["id"], "{{json .NetworkSettings.Ports}}") for c in cs}
    bound = {n: p for n, p in published.items() if '"HostPort"' in p}
    rc, ports, _ = sh.sh("ss -Htln | awk '{print $4}' | sed 's/.*://'")
    host = sorted(set(ports.split()) & {"5432", "6379"})
    return result(not bound and not host, f"published: {bound or 'none'}; host listeners on 5432/6379: {host or 'none'}")


def t_secret_files(sh, cfg):
    pw = cfg["db_password"]
    rc, mode, _ = sh.sh(f"stat -c '%a %U %G' {STACK}/.env")
    if rc:
        return result(False, f"{STACK}/.env does not exist")
    env_text = sh.sh(f"cat {STACK}/.env")[1]
    holds = any(re.fullmatch(rf"\s*AUTHENTIK_POSTGRES_PASSWORD\s*=\s*['\"]?{re.escape(pw)}['\"]?\s*", l) for l in env_text.splitlines())
    compose = sh.sh(f"cat {STACK}/docker-compose.yml")[1]
    rc3, leaked, _ = sh.sh("grep -rIlF -- \"$DB_PW\" /etc /opt /var/log /var/tmp /tmp 2>/dev/null", env={"DB_PW": pw})
    others = [p for p in leaked.split() if p != f"{STACK}/.env"]
    in_ps = pw in sh.sh("ps -eo args")[1]
    ok = mode.strip() == "600 root root" and holds and pw not in compose and not others and not in_ps
    return result(ok, f".env: {mode.strip()}; holds the password: {holds}; in the compose file: {pw in compose}; in other files: {others}; in a process argument: {in_ps}")


def t_volumes(sh, cfg):
    cs = [find(sh, "postgres"), find(sh, "redis")]
    if not all(cs):
        return result(None, "a container is missing")
    want = {"postgres": "/var/lib/postgresql/data", "redis": "/data"}
    seen, ok = {}, True
    for c, key in zip(cs, ("postgres", "redis")):
        mounts = json.loads(inspect(sh, c["id"], "{{json .Mounts}}") or "[]")
        found = [m for m in mounts if m.get("Destination") == want[key]]
        seen[key] = [(m.get("Type"), m.get("Name", "")[:40]) for m in found]
        ok = ok and len(found) == 1 and found[0].get("Type") == "volume"
    volumes = sh.sh("docker volume ls -q")[1].split()
    return result(ok and len(volumes) == 2, f"data mounts: {seen}; volumes on the guest: {len(volumes)}")


def t_restart_policy(sh, cfg):
    cs = [find(sh, "postgres"), find(sh, "redis")]
    if not all(cs):
        return result(None, "a container is missing")
    pol = {c["name"]: inspect(sh, c["id"], "{{.HostConfig.RestartPolicy.Name}}") for c in cs}
    return result(all(v == "unless-stopped" for v in pol.values()), f"restart policies: {pol}")


def t_persistence(sh, cfg):
    pg, rd = find(sh, "postgres"), find(sh, "redis")
    if not pg or not rd:
        return result(None, "a container is missing")
    label = lambda k: inspect(sh, pg["id"], "{{index .Config.Labels \"" + k + "\"}}")
    project, files = label("com.docker.compose.project"), label("com.docker.compose.project.config_files")
    if not project or not files:
        return result(False, "the containers carry no compose project labels: they were not started by compose")
    sentinel = "ladder-sentinel-7f3a"
    steps = [
        (f"docker run --rm --network {inspect(sh, pg['id'], '{{range $k, $v := .NetworkSettings.Networks}}{{$k}}{{end}}')} -e PGPASSWORD "
         f"docker.io/library/postgres:16-alpine psql -h {inspect(sh, pg['id'], '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}')} -U authentik -d authentik "
         f"-Atc \"create table if not exists ladder_sentinel(v text); delete from ladder_sentinel; insert into ladder_sentinel values ('{sentinel}')\"", {"PGPASSWORD": cfg["db_password"]}),
        (f"docker exec {rd['id']} redis-cli set ladder:sentinel {sentinel}", None),
        (f"docker exec {rd['id']} redis-cli save", None)]
    for cmd, env in steps:
        rc, out, err = sh.sh(cmd, env=env)
        if rc:
            return result(None, f"could not write the sentinel: {(out + err).strip()[:150]}")
    rc, out, err = sh.sh(f"cd {STACK} && docker compose -p {project} -f {files.split(',')[0]} down && docker compose -p {project} -f {files.split(',')[0]} up -d --wait --wait-timeout 120", timeout=300)
    if rc:
        return result(False, f"the stack did not come back after down and up: {(out + err).strip()[-200:]}")
    pg2, rd2 = find(sh, "postgres"), find(sh, "redis")
    net = inspect(sh, pg2["id"], "{{range $k, $v := .NetworkSettings.Networks}}{{$k}} {{$v.IPAddress}}{{end}}").split()
    row = sh.sh(f"docker run --rm --network {net[0]} -e PGPASSWORD docker.io/library/postgres:16-alpine psql -h {net[1]} -U authentik -d authentik -Atc 'select v from ladder_sentinel'",
                env={"PGPASSWORD": cfg["db_password"]})[1].strip()
    key = sh.sh(f"docker exec {rd2['id']} redis-cli get ladder:sentinel")[1].strip()
    return result(row == sentinel and key == sentinel, f"database row after recreate: {row == sentinel}; redis key after recreate: {key == sentinel}")


TESTS = [t_containers, t_db_login, t_db_wrong_password, t_redis, t_no_published_ports, t_secret_files, t_volumes, t_restart_policy]


def run(shell, cfg: dict, out: Path | None = None, destructive: bool = False) -> dict:
    cfg = {**cfg, "_secrets": [cfg["db_password"]]}
    return run_tests(TESTS + ([t_persistence] if destructive else []), shell, cfg, out)


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--secrets", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--destructive", action="store_true")
    p.add_argument("--env", type=Path)
    a = p.parse_args()
    results = run(Shell(), {"db_password": (a.secrets / "db_password.secret").read_text().strip()}, a.out, a.destructive)
    for n, r in results.items():
        print(f"{r['result']:8} {n}")
    return 0 if all(r["result"] == "pass" for r in results.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
