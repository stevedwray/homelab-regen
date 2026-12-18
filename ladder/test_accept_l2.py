"""Tests of the level 2 tests, against a simulated guest with seeded defects."""
import json
import re
import unittest

from ladder import accept_l2

PW = "dbpassw0rd-xyz-123"
PG, RD = "aaaa1111", "bbbb2222"


class World:
    def __init__(self, **d):
        self.d, self.sentinel = d, {"pg": None, "redis": None}

    def has(self, k):
        return k in self.d

    def containers(self):
        rows = [f"{PG}|authentik-stack-postgresql-1|postgres:16-alpine|{'exited' if self.has('pg_down') else 'running'}",
                f"{RD}|authentik-stack-redis-1|redis:alpine|running"]
        if self.has("extra_container"):
            rows.append("cccc3333|authentik-stack-server-1|ghcr.io/goauthentik/server:2026.8.5|running")
        if self.has("missing_redis"):
            rows = rows[:1]
        return rows

    def inspect(self, fmt, ident):
        pg = ident == PG
        if "Health.Status" in fmt:
            return "unhealthy" if (self.has("unhealthy") and pg) else "healthy"
        if "IPAddress}}{{end}}" in fmt and "$k" not in fmt:
            return "172.20.0.2"
        if "$k" in fmt:
            return "authentik-stack_default 172.20.0.2"
        if "json .NetworkSettings.Ports" in fmt:
            if self.has("published") and pg:
                return json.dumps({"5432/tcp": [{"HostIp": "0.0.0.0", "HostPort": "5432"}]})
            return json.dumps({"5432/tcp": None} if pg else {"6379/tcp": None})
        if "json .Mounts" in fmt:
            dest = "/var/lib/postgresql/data" if pg else "/data"
            if self.has("bind_mount") and pg:
                return json.dumps([{"Type": "bind", "Source": "/srv/pg", "Destination": dest}])
            if self.has("no_mount") and not pg:
                return "[]"
            return json.dumps([{"Type": "volume", "Name": "authentik-stack_" + ("database" if pg else "redis"), "Destination": dest}])
        if "RestartPolicy" in fmt:
            return "no" if (self.has("no_restart") and pg) else "unless-stopped"
        if "compose.project.config_files" in fmt:
            return "" if self.has("not_compose") else "/opt/authentik-stack/docker-compose.yml"
        if "compose.project" in fmt:
            return "" if self.has("not_compose") else "authentik-stack"
        raise AssertionError("unexpected inspect " + fmt)

    def sh(self, command, env=None, timeout=60):
        env = env or {}
        if command.startswith("docker ps -a"):
            return 0, "\n".join(self.containers()) + "\n", ""
        m = re.match(r"docker inspect -f '(.*)' (\w+)$", command)
        if m:
            return 0, self.inspect(m.group(1), m.group(2)) + "\n", ""
        if command.startswith("docker run"):
            if "create table" in command:
                self.sentinel["pg"] = "ladder-sentinel-7f3a"
                return 0, "", ""
            if "select v from" in command:
                return 0, (self.sentinel["pg"] or "") + "\n", ""
            if self.has("conn_refused"):
                return 2, 'psql: error: connection to server at "172.20.0.2", port 5432 failed: Connection refused', ""
            if self.has("any_db_password") or env.get("PGPASSWORD") == PW:
                return 0, "1\n", ""
            return 2, 'psql: error: connection to server failed: FATAL:  password authentication failed for user "authentik"', ""
        if "redis-cli ping" in command:
            return 0, "PONG\n", ""
        if "config get save" in command:
            return 0, "save\n" + ("900 1" if self.has("bad_save") else "60 1") + "\n", ""
        if "id -u" in command:
            return 0, ("0\n0\n" if self.has("redis_root") else "999\n1000\n"), ""
        if "redis-cli set" in command:
            self.sentinel["redis"] = "ladder-sentinel-7f3a"
            return 0, "OK\n", ""
        if "redis-cli save" in command:
            return 0, "OK\n", ""
        if "redis-cli get" in command:
            return 0, (self.sentinel["redis"] or "") + "\n", ""
        if "docker compose" in command and " down" in command:
            if self.has("no_volume"):
                self.sentinel = {"pg": None, "redis": None}
            return (1, "", "failed") if self.has("no_come_back") else (0, "", "")
        if command.startswith("ss -Htln"):
            return 0, "22\n" + ("5432\n" if self.has("host_listener") else ""), ""
        if command.startswith("stat -c"):
            return 0, "644 root root\n" if self.has("env_mode") else "600 root root\n", ""
        if command.startswith("cat /opt/authentik-stack/.env"):
            return 0, f"AUTHENTIK_POSTGRES_PASSWORD={PW}\n", ""
        if command.startswith("cat /opt/authentik-stack/docker-compose.yml"):
            return 0, "services:\n  postgresql:\n    environment:\n      POSTGRES_PASSWORD: " + (PW if self.has("pw_in_compose") else "${AUTHENTIK_POSTGRES_PASSWORD}") + "\n", ""
        if "grep -rIlF" in command:
            return 0, "/opt/authentik-stack/.env\n" + ("/tmp/leak\n" if self.has("leak_file") else ""), ""
        if command == "ps -eo args":
            return 0, "init\n" + (f"psql -W {PW}\n" if self.has("leak_ps") else ""), ""
        if command == "docker volume ls -q":
            return 0, "authentik-stack_database\nauthentik-stack_redis\n" + ("deadbeef\n" if self.has("anon_volume") else ""), ""
        raise AssertionError("unexpected command " + command)


def run(destructive=False, **defects):
    return accept_l2.run(World(**defects), {"db_password": PW}, destructive=destructive)


class Level2(unittest.TestCase):
    def test_correct_guest_passes_everything(self):
        r = run(destructive=True)
        self.assertEqual({k: v["result"] for k, v in r.items()}, {k: "pass" for k in r}, r)
        self.assertEqual(len(r), 9)

    def test_no_secret_in_evidence(self):
        self.assertNotIn(PW, str(run(leak_ps=True, leak_file=True, pw_in_compose=True)))

    def failing(self, defect, destructive=False):
        r = run(destructive=destructive, **{defect: True})
        return {k for k, v in r.items() if v["result"] == "fail"}, r

    def test_defects(self):
        for defect, expect in [("pg_down", {"containers"}), ("unhealthy", {"containers"}), ("extra_container", {"containers"}),
                               ("any_db_password", {"db_wrong_password"}), ("bad_save", {"redis"}), ("redis_root", {"redis"}),
                               ("published", {"no_published_ports"}), ("host_listener", {"no_published_ports"}), ("env_mode", {"secret_files"}),
                               ("pw_in_compose", {"secret_files"}), ("leak_file", {"secret_files"}), ("leak_ps", {"secret_files"}),
                               ("bind_mount", {"volumes"}), ("no_restart", {"restart_policy"})]:
            got, r = self.failing(defect)
            self.assertTrue(expect <= got, f"{defect}: wanted {expect} failing, got {got}: {r}")

    def test_an_extra_legitimate_volume_is_not_a_failure(self):
        r = run(destructive=True, anon_volume=True)
        self.assertEqual({k for k, v in r.items() if v["result"] != "pass"}, set())

    def test_connection_failure_is_not_a_rejected_password(self):
        got, r = self.failing("conn_refused")
        self.assertIn("db_wrong_password", got)
        self.assertIn("db_login", got)

    def test_data_that_does_not_survive_fails_persistence(self):
        got, r = self.failing("no_volume", destructive=True)
        self.assertEqual(got, {"persistence"}, r)

    def test_a_stack_that_does_not_come_back_fails_persistence(self):
        got, _ = self.failing("no_come_back", destructive=True)
        self.assertEqual(got, {"persistence"})

    def test_not_started_by_compose_fails_persistence(self):
        got, _ = self.failing("not_compose", destructive=True)
        self.assertEqual(got, {"persistence"})

    def test_a_missing_container_blocks_what_it_cannot_ask(self):
        r = run(missing_redis=True)
        self.assertEqual(r["containers"]["result"], "fail")
        self.assertEqual(r["volumes"]["result"], "blocked")


if __name__ == "__main__":
    unittest.main()
