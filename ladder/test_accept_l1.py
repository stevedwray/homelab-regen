"""Tests of the level 1 tests: a simulated guest that is right passes every test, and each seeded defect fails the test that names it."""
import re
import unittest
from pathlib import Path

from ladder import accept_l1

PW = "s3cretpassw0rd-abc"
EGRESS = "10.99.0.30"


class World:
    """A pretend guest. Each keyword is a defect; none given is a correct deployment."""

    def __init__(self, **d):
        self.d = d

    def has(self, k):
        return k in self.d

    def sh(self, command, env=None, timeout=60):
        env = env or {}
        d = self.d
        if "dpkg-query" in command:
            return 0, "deinstall ok config-files" if self.has("not_installed") else "install ok installed", ""
        if "is-enabled" in command:
            return 0, "disabled\n" if self.has("disabled") else "enabled\n", ""
        if "is-active" in command:
            return 0, "inactive\n" if self.has("stopped") else "active\n", ""
        if "http_connect" in command:
            return 0, "200" if self.has("passthrough_open") else "403", ""
        if "http_code" in command:
            if self.has("down"):
                return 7, "", "refused"
            path = re.search(r"3142(/\S*?)'", command).group(1)
            auth = env.get("CURL_AUTH", "")
            if path == "/acng-report.html":
                return 0, "200", ""
            if self.has("open_admin"):
                return 0, "200", ""
            if self.has("any_password") and auth:
                return 0, "200", ""
            if auth == f"admin:{PW}":
                return 0, "200", ""
            return 0, "401", ""
        if command.startswith("cat /etc/apt-cacher-ng/acng.conf"):
            lines = ["# comment", "CacheDir: /var/cache/apt-cacher-ng"]
            if not self.has("no_proxy_line"):
                lines.append(f"Proxy: http://{'10.99.0.99' if self.has('wrong_proxy') else EGRESS}:3128")
            if self.has("two_proxy_lines"):
                lines.append(f"Proxy: http://{EGRESS}:3128")
            if self.has("passthrough_line"):
                lines.append("PassThroughPattern: .*")
            return 0, "\n".join(lines) + "\n", ""
        if command.startswith("cat /etc/apt-cacher-ng/security.conf"):
            return 0, f"# x\nAdminAuth: admin:{'other' if self.has('wrong_auth_line') else PW}\n", ""
        if command.startswith("stat -c '%a %U %G'"):
            return 0, "644 root root\n" if self.has("mode644") else "640 root apt-cacher-ng\n", ""
        if "grep -rIlF" in command:
            files = ["/etc/apt-cacher-ng/security.conf"] + (["/tmp/leak.txt"] if self.has("leak_file") else [])
            return 0, "\n".join(files) + "\n", ""
        if command == "ps -eo args":
            return 0, "init\n" + (f"curl -u admin:{PW} x\n" if self.has("leak_ps") else ""), ""
        if command.startswith("stat -c '%U:%G'"):
            return 0, "root:root\n" if self.has("dir_root") else "apt-cacher-ng:apt-cacher-ng\n", ""
        if command.startswith("cat /var/lib/validation/baseline"):
            return (1, "", "no") if self.has("no_baseline") else (0, "22\n", "")
        if command.startswith("ss -Htln"):
            return 0, "22\n3142\n" + ("8080\n" if self.has("extra_port") else ""), ""
        raise AssertionError("unexpected command " + command)


def run(**defects):
    return accept_l1.run(World(**defects), {"admin_password": PW, "egress": EGRESS})


class Level1(unittest.TestCase):
    def test_correct_guest_passes_everything(self):
        r = run()
        self.assertEqual({k: v["result"] for k, v in r.items()}, {k: "pass" for k in r}, r)
        self.assertEqual(len(r), 9)

    def test_no_secret_in_evidence(self):
        self.assertNotIn(PW, str(run(leak_ps=True, leak_file=True)))

    def seeded(self, defect, failing, blocked=()):
        r = run(**{defect: True})
        got = {k for k, v in r.items() if v["result"] == "fail"}
        self.assertEqual(got, set(failing), f"{defect}: {r}")
        self.assertEqual({k for k, v in r.items() if v["result"] == "blocked"}, set(blocked))

    def test_defects(self):
        self.seeded("not_installed", ["package"])
        self.seeded("disabled", ["service"])
        self.seeded("stopped", ["service"])
        self.seeded("open_admin", ["admin_login"])
        self.seeded("any_password", ["admin_login"])
        self.seeded("passthrough_open", ["no_passthrough"])
        self.seeded("no_proxy_line", ["config"])
        self.seeded("wrong_proxy", ["config"])
        self.seeded("two_proxy_lines", ["config"])
        self.seeded("passthrough_line", ["config"])
        self.seeded("mode644", ["secret_files"])
        self.seeded("leak_file", ["secret_files"])
        self.seeded("leak_ps", ["secret_files"])
        self.seeded("wrong_auth_line", ["secret_files"])
        self.seeded("dir_root", ["data_dir"])
        self.seeded("extra_port", ["no_extras"])

    def test_a_refused_connection_never_passes_the_login_test(self):
        r = run(down=True)
        self.assertEqual(r["admin_login"]["result"], "fail")
        self.assertEqual(r["report"]["result"], "fail")

    def test_missing_baseline_is_blocked_not_passed(self):
        self.assertEqual(run(no_baseline=True)["no_extras"]["result"], "blocked")


if __name__ == "__main__":
    unittest.main()
