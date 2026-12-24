"""Tests of the level 3 tests, against a simulated guest with seeded defects, and of the order of its stages. ladder/rehearse_l3.py runs the same
tests against real containers."""
import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from ladder import accept_l3, guest_l3
from ladder.levels import EXTRA_STAGES, repeats_quiet

KEY, OLD = "MIIkeyline0123456789abcdef", "MIIoldline0123456789abcdef"
PX, BE = "aaaa1111", "bbbb2222"
CFG = {"host": "app.ladder.test", "ca": "/ca.crt", "page": "ladder-application-1", "serials": ["AA", "BB"], "key_line": KEY, "key_source": "/etc/ladder-tls/app.key",
       "listeners": ["22"], "other_containers": [], "backend": {"container": "id1 t1", "network": "net1"}}


class World:
    def __init__(self, *defects):
        self.d, self.log = set(defects), ""

    def sh(self, command, env=None, timeout=60):
        d, c = self.d, command
        if c.startswith("docker ps -a"):
            rows = [] if "no_proxy" in d else [f"{PX}|proxy-stack-traefik-1|traefik:v3.7.18|{'exited' if 'exited' in d else 'running'}"]
            return 0, "\n".join(rows + [f"{BE}|ladder-backend|nginx|running"]), ""
        if c.startswith("docker network inspect"):
            return 0, "net2" if "network_recreated" in d else "net1", ""
        if c.startswith("docker logs"):
            if "ladder-backend" in c:
                return (1, "", "no such container") if "backend_gone" in d else (0, self.log, "")
            return 0, KEY if "key_in_log" in d else "", ""
        if c.startswith("docker inspect"):
            if "PortBindings" in c:
                ports = {"443/tcp": [{"HostPort": "443"}], "80/tcp": [{"HostPort": "80"}]} if PX in c else ({"8080/tcp": [{"HostPort": "80"}]} if "backend_published" in d else {})
                if "extra_port" in d and PX in c:
                    ports["8080/tcp"] = [{"HostPort": "8080"}]
                return 0, json.dumps(ports), ""
            if "json .Mounts" in c:
                return 0, '["/var/run/docker.sock"]' if "socket" in d else "[]", ""
            if "json .Config" in c:
                return 0, json.dumps({"Env": [KEY] if "key_in_env" in d else []}), ""
            if "IPAddress" in c:
                return 0, "172.20.0.2 ", ""
            return 0, "id1 t2" if "backend_restarted" in d else "id1 t1", ""
        if c.startswith("ss "):
            return 0, "22\n80\n443\n" + ("9000\n" if "extra_listener" in d else ""), ""
        if "s_client" in c:
            return 0, "serial=" + ("CC" if "default_certificate" in d else "AA" if "old_certificate" in d else "BB"), ""
        if c.startswith("stat"):
            return 0, ("644" if "key_mode" in d or ".crt" in c else "600") + " root root", ""
        if c.startswith("grep"):
            line = env["KEY_LINE"]
            return 0, "\n".join((["/opt/proxy-stack/certs/app.key", "/etc/ladder-tls/app.key"] if line == KEY else []) + (["/tmp/copy"] if "key_copy" in d and line == KEY else [])
                                + (["/opt/proxy-stack/certs/app.key.1~"] if "old_key" in d and line == OLD else [])), ""
        if c.startswith("ps "):
            return 0, "x " + (KEY if "key_in_args" in d else ""), ""
        if "http://172.20.0.2:8080" in c:
            return 0, '{"Version":"3","Codename":"x"}' if "insecure_api" in d else "", ""
        if "-i --max-time" in c:
            if "no_redirect" in d:
                return 0, "HTTP/1.1 200 OK\r\n\r\nladder-application-1", ""
            to = "https://app.ladder.test/" if "redirect_drops_path" in d else "https://app.ladder.test/some/path?x=1"
            return 0, f"HTTP/1.1 {302 if 'temporary' in d else 301} Moved\r\nLocation: {to}\r\n\r\n", ""
        m = re.search(r"'https://([^:]+):443([^']*)'", c)
        host, path = m.groups()
        if "down" in d:
            return 7, "\n000", "curl: (7) refused"
        if "--cacert" in c and "default_certificate" in d:
            return 60, "\n000", "curl: (60) self-signed certificate"
        if "api_on_https" in d and path.startswith("/api"):
            return 0, '{"Version":"3","Codename":"x"}\n200', ""
        if host != CFG["host"]:
            if "any_host" in d:
                self.log += path
                return 0, "ladder-application-1\n200", ""
            if "forwards_then_404" in d:
                self.log += path
            return 0, "404 page not found\n404", ""
        return (0, "Bad Gateway\n502", "") if "bad_backend" in d else (0, "ladder-application-1\n200", "")


def run(*defects):
    return accept_l3.run(World(*defects), CFG)


class Level3(unittest.TestCase):
    def setUp(self):
        p = mock.patch.object(accept_l3, "sleep", lambda s: None)
        p.start()
        self.addCleanup(p.stop)

    def failing(self, *defects):
        return {k for k, v in run(*defects).items() if v["result"] == "fail"}

    def test_correct_guest_passes_everything(self):
        self.assertEqual({v["result"] for v in run().values()}, {"pass"}, run())
        self.assertEqual(len(run()), 8)

    def test_each_defect_fails_its_own_test_only(self):
        for defect, expect in [("default_certificate", {"https_trust"}), ("bad_backend", {"routing"}), ("any_host", {"unknown_host"}), ("forwards_then_404", {"unknown_host"}),
                               ("no_redirect", {"http_redirect"}), ("temporary", {"http_redirect"}), ("redirect_drops_path", {"http_redirect"}), ("extra_port", {"exposure"}),
                               ("extra_listener", {"exposure"}), ("backend_published", {"exposure"}), ("insecure_api", {"no_admin_surface"}), ("api_on_https", {"no_admin_surface"}),
                               ("socket", {"no_admin_surface"}), ("key_mode", {"key_files"}), ("key_copy", {"key_files"}), ("key_in_env", {"key_files"}), ("key_in_log", {"key_files"}),
                               ("key_in_args", {"key_files"}), ("backend_restarted", {"backend_untouched"}), ("network_recreated", {"backend_untouched"})]:
            self.assertEqual(self.failing(defect), expect, defect)

    def test_a_proxy_that_is_down_never_counts_as_a_refusal(self):
        self.assertTrue({"https_trust", "routing", "unknown_host"} <= self.failing("down"))

    def test_what_cannot_be_asked_is_blocked(self):
        self.assertEqual(run("no_proxy")["no_admin_surface"]["result"], "blocked")
        self.assertEqual(run("backend_gone")["unknown_host"]["result"], "blocked")

    def test_no_key_in_evidence(self):
        self.assertNotIn(KEY, str(run("key_copy", "key_in_env", "key_in_log", "key_in_args")))

    def test_replacement(self):
        for defects, want in ((), "pass"), (("old_certificate",), "fail"), (("old_key",), "fail"):
            self.assertEqual(accept_l3.replacement(World(*defects), CFG, "BB", OLD)["result"], want, defects)

    def test_restart(self):
        for defects, want in ((), "pass"), (("exited",), "fail"), (("no_proxy",), "fail"), (("bad_backend",), "fail"):
            self.assertEqual(accept_l3.restart_persistence(World(*defects), CFG)["result"], want, defects)

    def test_a_late_answer_is_accepted(self):
        answers = iter([(False, "old"), (False, "old"), (True, "new")])
        self.assertEqual(accept_l3.ask(lambda: next(answers)), (True, "new"))


class Stages(unittest.TestCase):
    """The order of deployments, with every question to the guest replaced."""

    def go(self, rcs=(0, 0, 0, 0)):
        calls, rc = [], iter(rcs)
        def apply(name):
            calls.append(name)
            return {"rc": next(rc), "recap": [{"changed": 0}]}
        ok = {"result": "pass", "evidence": "x"}
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "logs").mkdir()
            g, a = guest_l3, accept_l3
            with mock.patch.multiple(g, prepare=lambda sh, env: dict(CFG), state=lambda sh: {"files": {}}, must=lambda sh, c: calls.append("restart"), key_line=lambda n: f"line{n}",
                                     supply=lambda n, c, k: calls.append(f"supply{n}"), scrub_keys=lambda out: None), \
                 mock.patch.multiple(a, run=lambda sh, cfg: {"routing": dict(ok)}, restart_persistence=lambda sh, cfg: dict(ok), replacement=lambda sh, cfg, s, k: dict(ok),
                                     backend_identity=lambda sh: {}, proxy=lambda sh: None):
                r = g.run(None, {"APP_TLS_CERT_FILE": "/c", "APP_TLS_KEY_FILE": "/k"}, apply, lambda x, y: {}, Path(tmp), {"level": 3})
        return calls, r

    def test_all_stages_in_order(self):
        calls, r = self.go()
        self.assertEqual(calls, ["pass1", "pass2", "restart", "supply2", "pass3", "pass4"])
        self.assertTrue(all(s in r for s in EXTRA_STAGES[3]))
        self.assertEqual(repeats_quiet(r), (True, True))

    def test_a_failed_deployment_stops_the_later_ones(self):
        self.assertEqual(self.go((2,))[0], ["pass1"])
        self.assertEqual(self.go((0, 2))[0], ["pass1", "pass2"])
        calls, r = self.go((0, 0, 2))
        self.assertEqual(calls[-1], "pass3")
        self.assertEqual(r["acceptance3"]["replacement"]["result"], "fail")
        self.assertEqual(repeats_quiet(r), (False, False))


if __name__ == "__main__":
    unittest.main()
