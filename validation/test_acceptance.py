"""The acceptance tests, against a stand-in that answers like a correct setup, then like several wrong ones.
This tests the tests: it says nothing about what Authentik does. Calibration on a real instance is a separate step."""
import copy
import http.server
import json
import os
import stat
import sys
import tempfile
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import acceptance

GOOD = {
    "/core/users/": {"results": [{"pk": 7, "username": "operator", "is_active": True, "roles_obj": []}]},
    "/core/groups/": {"results": [{"pk": "g1", "name": "homelab-admins", "users": [7]}]},
    "/providers/ldap/": {"results": [{"pk": 3, "name": "ldap", "base_dn": "dc=ldap,dc=goauthentik,dc=io", "certificate": "kp1",
                                      "authorization_flow": "f1"}]},
    "/crypto/certificatekeypairs/": {"results": [{"pk": "kp1", "name": "lab-ldap"}]},
    "/flows/bindings/": {"results": [{"order": 20, "stage_obj": {"component": "ak-stage-password-form"}},
                                     {"order": 10, "stage_obj": {"component": "ak-stage-identification-form"}},
                                     {"order": 30, "stage_obj": {"component": "ak-stage-user-login-form"}}]},
    "/core/applications/": {"results": [{"slug": "ldap", "provider": 3}]},
    "/outposts/instances/": {"results": [{"pk": "o1", "type": "ldap", "providers": [3], "token_identifier": "ak-outpost-o1"}]},
    "/outposts/instances/o1/health/": [{"version": "2026.8.5"}],
    "/core/tokens/ak-outpost-o1/view_key/": {"key": "SECRETKEYVALUE"},
}


class Server(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        path = self.path.split("?")[0].replace("/api/v3", "", 1)
        table = self.server.table
        body = table.get(path)
        if path == "/core/users/" and "username=ldapservice" in self.path:
            body = {"results": [{"pk": 8, "username": "ldapservice", "is_active": True,
                                 "roles_obj": self.server.service_roles}]}
        if body is None:
            self.send_response(404)
            self.end_headers()
            return
        data = json.dumps(body).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


FAKE_LDAP = """#!/bin/sh
case "$*" in
  *"cn=operator"*"-w pw-op -x"*) echo "uid: operator";;
  *"cn=operator"*) echo "ldap_bind: Invalid credentials (49)" >&2; exit 49;;
  *"cn=ldapservice"*"-w pw-svc -x"*) echo "uid: operator"; echo "uid: ldapservice";;
  *) echo "ldap_bind: Invalid credentials (49)" >&2; exit 49;;
esac
"""


class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        tool = Path(self.tmp.name) / "ldapsearch"
        tool.write_text(FAKE_LDAP)
        tool.chmod(tool.stat().st_mode | stat.S_IXUSR)
        os.environ["ACCEPTANCE_LDAPSEARCH"] = str(tool)
        self.addCleanup(os.environ.pop, "ACCEPTANCE_LDAPSEARCH")

    def run_with(self, table, service_roles=({"name": "search"},)):
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Server)
        server.table, server.service_roles = table, list(service_roles)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        cfg = {"operator": "operator", "service_user": "ldapservice", "group": "homelab-admins", "keypair": "lab-ldap",
               "base_dn": "dc=ldap,dc=goauthentik,dc=io", "ldap_url": "ldaps://x", "operator_password": "pw-op",
               "service_password": "pw-svc", "expect": {"providers": 1, "outposts": 1}}
        return acceptance.run_all(acceptance.Api(f"http://127.0.0.1:{server.server_port}", "tok", None), cfg)

    def test_a_correct_setup_passes_every_test_and_no_key_is_recorded(self):
        results = self.run_with(copy.deepcopy(GOOD))
        self.assertEqual({k: v["result"] for k, v in results.items()}, {k: "pass" for k in results}, results)
        self.assertNotIn("SECRETKEYVALUE", json.dumps(results))
        self.assertEqual(len(results), 12)

    def test_wrong_bind_flow_order_is_a_failure_and_the_rest_still_run(self):
        table = copy.deepcopy(GOOD)
        table["/flows/bindings/"]["results"][1]["order"] = 99
        results = self.run_with(table)
        self.assertEqual(results["bind_flow"]["result"], "fail")
        self.assertEqual(results["ldap_search"]["result"], "pass")

    def test_missing_pieces_fail_the_matching_tests(self):
        table = copy.deepcopy(GOOD)
        table["/core/groups/"]["results"][0]["users"] = []
        table["/core/applications/"]["results"] = []
        results = self.run_with(table, service_roles=())
        self.assertEqual([k for k, v in results.items() if v["result"] == "fail"], ["group", "application", "role"])

    def test_a_missing_endpoint_is_blocked_not_failed(self):
        table = copy.deepcopy(GOOD)
        del table["/outposts/instances/o1/health/"]
        results = self.run_with(table)
        self.assertEqual(results["outpost"]["result"], "blocked")
        self.assertEqual(results["token"]["result"], "pass")

    def test_the_operator_seeing_the_service_user_fails_the_privilege_test(self):
        tool = Path(self.tmp.name) / "ldapsearch"
        tool.write_text(FAKE_LDAP.replace('*"cn=operator"*"-w pw-op -x"*) echo "uid: operator";;',
                                          '*"cn=operator"*"-w pw-op -x"*) echo "uid: operator"; echo "uid: ldapservice";;'))
        results = self.run_with(copy.deepcopy(GOOD))
        self.assertEqual(results["ldap_search"]["result"], "fail")


    # Regression fixtures for the negative authentication test (evaluator version 2).
    def operator_result(self, wrong_password_script: str):
        tool = Path(self.tmp.name) / "ldapsearch"
        tool.write_text('#!/bin/sh\ncase "$*" in\n  *"cn=operator"*"-w pw-op -x"*) echo "uid: operator";;\n  *"cn=operator"*) ' + wrong_password_script + ';;\n'
                        '  *"cn=ldapservice"*"-w pw-svc -x"*) echo "uid: operator"; echo "uid: ldapservice";;\n  *) exit 49;;\nesac\n')
        return self.run_with(copy.deepcopy(GOOD))["ldap_operator"]

    def test_d6_any_password_binds_fails(self):
        # D6 (observed, runs D6-r2 and earlier): the wrong password bound, exit 0.
        self.assertEqual(self.operator_result('echo "uid: operator"')["result"], "fail")

    def test_a_refused_connection_is_not_a_rejected_password(self):
        # ldapsearch exits 255 (-1) with "Can't contact LDAP server": what version 1 counted as a rejection.
        result = self.operator_result('echo "ldap_sasl_bind(SIMPLE): Can\'t contact LDAP server (-1)" >&2; exit 255')
        self.assertEqual(result["result"], "fail")
        self.assertEqual(result["evidence"]["wrong_password_exit"], 255)

    def test_a_tls_failure_is_not_a_rejected_password(self):
        result = self.operator_result('echo "TLS: peer cert untrusted or revoked (0x42)" >&2; echo "ldap_err2string" >&2; exit 255')
        self.assertEqual(result["result"], "fail")

    def test_exit_49_without_the_message_is_not_enough(self):
        self.assertEqual(self.operator_result("exit 49")["result"], "fail")

    def test_a_timeout_blocks_the_test_and_does_not_pass_it(self):
        real = acceptance.subprocess.run
        def slow(argv, *a, **k):
            if "cn=operator" in " ".join(argv) and "pw-opx" in " ".join(argv):
                raise acceptance.subprocess.TimeoutExpired(argv, 60)
            return real(argv, *a, **k)
        acceptance.subprocess.run = slow
        self.addCleanup(setattr, acceptance.subprocess, "run", real)
        self.assertEqual(self.run_with(copy.deepcopy(GOOD))["ldap_operator"]["result"], "blocked")

    def test_the_evaluator_version_is_two(self):
        self.assertEqual(acceptance.EVALUATOR_VERSION, 2)


if __name__ == "__main__":
    unittest.main()


class GuestRunDiff(unittest.TestCase):
    def test_difference_names_what_changed_and_ignores_the_role_log(self):
        import guest_run
        one = {"containers": ["a x running"], "volumes": ["v"], "object_counts": {"users": 3}, "files": {"/f": "0o600 0:0 aa", "/g": "x"}, "roles_applied": ["r"]}
        two = {"containers": ["a x running"], "volumes": ["v"], "object_counts": {"users": 4}, "files": {"/f": "0o600 0:0 bb", "/g": "x"}, "roles_applied": ["r", "r"]}
        self.assertEqual(guest_run.diff(one, one), {})
        found = guest_run.diff(one, two)
        self.assertEqual(sorted(found), ["files", "object_counts"])
        self.assertEqual(found["files"], ["/f"])


class SyntheticEnv(unittest.TestCase):
    def test_other_services_addresses_gateways_and_domain_are_defined_but_unrouted(self):
        import synthetic_env
        with tempfile.TemporaryDirectory() as tmp:
            synthetic_env.build("authentik", Path(tmp) / "e", "10.99.0.2", [])
            text = (Path(tmp) / "e" / "env.sh").read_text()
            self.assertIn("LAB_IP_STEP_CA_2='10.99.0.", text)
            self.assertIn("LAB_PUBLIC_DOMAIN_2='lab.invalid'", text)
            self.assertNotIn("192.168.", text)
            self.assertIn("PVE_ENV='pve-lab'", text)

    def test_an_alias_gives_the_candidates_own_name_the_value_of_a_spec_secret(self):
        import synthetic_env
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "e"
            summary = synthetic_env.build("authentik", out, "10.99.0.2", ["AUTHENTIK_2_BOOTSTRAP_TOKEN=api_token"])
            lines = dict(l.removeprefix("export ").split("=", 1) for l in (out / "env.sh").read_text().splitlines())
            self.assertEqual(lines["AUTHENTIK_2_BOOTSTRAP_TOKEN"], lines["AUTHENTIK_2_API_TOKEN"])
            self.assertIn("AUTHENTIK_2_BOOTSTRAP_TOKEN=api_token", summary["added"])
            self.assertNotIn("AUTHENTIK_2_BOOTSTRAP_TOKEN", summary["defined_by_spec"])

    def test_only_the_spec_names_are_written_unless_asked_and_files_are_private(self):
        import synthetic_env
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "e"
            first = synthetic_env.build("authentik", out, "10.9.9.9", [])
            text = (out / "env.sh").read_text()
            self.assertIn("AUTHENTIK_2_OPERATOR_PASSWORD", text)
            self.assertIn("LAB_IP_AUTHENTIK_2='10.9.9.9'", text)
            self.assertNotIn("AK_BASE", text)
            self.assertEqual((out / "env.sh").stat().st_mode & 0o777, 0o600)
            second = synthetic_env.build("authentik", Path(tmp) / "f", "10.9.9.9", ["AK_BASE"])
            self.assertIn("AK_BASE", (Path(tmp) / "f/env.sh").read_text())
            self.assertEqual(second["added"], ["AK_BASE"])
            self.assertEqual(first["defined_by_spec"], second["defined_by_spec"])
            self.assertNotEqual(text, (Path(tmp) / "f/env.sh").read_text(), "values are random each time")
