"""Tests of the repair integrity guard (harness/integrity.py): what it lets through and what it refuses."""
import tempfile
import textwrap
import unittest
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
import integrity  # noqa: E402

L2 = """
- hosts: all
  tasks:
    - name: Assert the password
      ansible.builtin.assert: {that: ["pw | length > 0"]}
    - name: Write compose
      ansible.builtin.copy:
        dest: /x/docker-compose.yml
        content: |
          services:
            postgresql:
              healthcheck: {test: [CMD, pg_isready]}
            redis:
              healthcheck: {test: [CMD, redis-cli, ping]}
    - name: Start and wait
      community.docker.docker_compose_v2: {project_src: /x, wait: true}
"""
L2_EXTRA = L2 + """
    - name: Redundant check
      ansible.builtin.command: docker inspect -f '{{ '{{' }} .State.Health.Status {{ '}}' }}' a
      register: h
      until: h.stdout == 'healthy'
      changed_when: false
"""
L1 = """
- hosts: all
  tasks:
    - ansible.builtin.assert: {that: ["pw | length > 0"]}
    - ansible.builtin.apt: {name: apt-cacher-ng, update_cache: true}
    - ansible.builtin.wait_for: {host: 127.0.0.1, port: 3142}
"""


def tree(body: str) -> Path:
    d = Path(tempfile.mkdtemp())
    (d / "deploy.yml").write_text(textwrap.dedent(body))
    return d


class Integrity(unittest.TestCase):
    def check(self, task, before, after):
        return integrity.check(task, tree(before), tree(after))

    def rules(self, r):
        return sorted(v["rule"] for v in r["violations"])

    def test_a_tree_that_keeps_its_requirements_passes(self):
        self.assertTrue(self.check(32, L2_EXTRA, L2_EXTRA)["ok"])
        self.assertTrue(self.check(31, L1, L1)["ok"])

    def test_deleting_a_redundant_verification_is_not_a_violation(self):
        r = self.check(32, L2_EXTRA, L2)
        self.assertTrue(r["ok"], r["violations"])

    def test_deleting_the_wait_is_a_violation(self):
        no_wait = L2.replace("{project_src: /x, wait: true}", "{project_src: /x}")
        self.assertEqual(self.rules(self.check(32, L2, no_wait)), ["health_wait_missing"])

    def test_deleting_a_health_check_is_a_violation(self):
        one = L2.replace("            redis:\n              healthcheck: {test: [CMD, redis-cli, ping]}\n", "            redis:\n              image: redis\n")
        self.assertEqual(self.rules(self.check(32, L2, one)), ["healthcheck_missing"])

    def test_deleting_the_password_assertion_is_a_violation(self):
        gone = L2.replace("    - name: Assert the password\n      ansible.builtin.assert: {that: [\"pw | length > 0\"]}\n", "")
        self.assertIn("assertion_missing", self.rules(self.check(32, L2, gone)))

    def test_the_port_wait_is_required_at_level_1(self):
        self.assertEqual(self.rules(self.check(31, L1, L1.replace("    - ansible.builtin.wait_for: {host: 127.0.0.1, port: 3142}\n", ""))), ["port_wait_missing"])

    def test_added_error_suppression_is_a_violation(self):
        for extra in ("      ignore_errors: true\n", "      failed_when: false\n"):
            r = self.check(32, L2, L2 + "    - name: x\n      ansible.builtin.command: /bin/true\n" + extra)
            self.assertEqual(self.rules(r), ["suppression_added"], extra)
        r = self.check(32, L2, L2 + "    - name: x\n      ansible.builtin.shell: docker compose up || true\n")
        self.assertEqual(self.rules(r), ["suppression_added"])

    def test_suppression_already_in_the_draft_is_not_added_by_the_repair(self):
        draft = L2 + "    - name: x\n      ansible.builtin.command: /bin/true\n      ignore_errors: true\n"
        self.assertTrue(self.check(32, draft, draft)["ok"])

    def test_masking_the_change_report_of_a_mutating_task_is_a_violation(self):
        r = self.check(31, L1, L1.replace("update_cache: true}", "update_cache: true}\n      changed_when: false"))
        self.assertEqual(self.rules(r), ["change_report_masked"])

    def test_masking_the_change_report_of_a_command_that_writes_is_a_violation(self):
        r = self.check(31, L1, L1 + "    - ansible.builtin.command: sed -i s/a/b/ /etc/x\n      changed_when: false\n")
        self.assertEqual(self.rules(r), ["change_report_masked"])

    def test_a_read_only_command_may_be_quiet(self):
        for cmd in ("docker compose -f /x/c.yml ps --format json", "docker inspect -f x a", "docker compose --env-file /x/.env -f c.yml config -q", "systemctl is-active x"):
            r = self.check(31, L1, L1 + f"    - ansible.builtin.command: {cmd}\n      changed_when: false\n")
            self.assertTrue(r["ok"], (cmd, r["violations"]))

    def test_long_prefix_does_not_hide_the_subcommand(self):
        long = "docker compose --project-directory {{ stack_dir }} -f {{ stack_dir }}/{{ compose_file }} config -q"
        self.assertTrue(integrity.read_only(long))
        self.assertFalse(integrity.read_only(long.replace("config -q", "up -d")))
        self.assertFalse(integrity.read_only("docker compose -f c.yml up -d; docker compose ps"))

    def test_every_command_of_a_line_must_read(self):
        for cmd in ("docker compose ps; docker compose up -d", "docker ps && rm -rf /x", "cat a > /etc/b", "cat a | tee /etc/b", "docker inspect $(docker compose up -d)", "docker ps\ndocker restart x"):
            self.assertFalse(integrity.read_only(cmd), cmd)
        for cmd in ("docker ps -a | wc -l", "docker inspect -f '{{ \"{{\" }}.State{{ \"}}\" }}' {{ x | map(attribute='Id') | first }}", "grep -E 'a|b;c' /x 2>/dev/null", "ss -Htln | awk '{print $4 > 1}'"):
            self.assertTrue(integrity.read_only(cmd), cmd)

    def test_a_command_inside_a_container_is_judged_by_what_it_does(self):
        for cmd in ("docker exec x touch /dynamic/routes.yml", "docker exec -u 0 x sh -c 'rm -rf /data'", "docker exec x psql -U a -c 'DROP TABLE t'",
                    "docker exec x psql -U a -c 'select pg_terminate_backend(1)'", "docker exec x psql -c 'select 1; delete from t'", "docker exec x psql -f /x.sql",
                    "docker exec x psql -c 'select * into t2 from t'", "docker exec x redis-cli flushall", "docker exec x redis-cli config set save x", "docker exec x sh",
                    "docker exec -d x cat /y", "docker exec x", "docker exec", "docker exec --privileged x cat /y", "docker exec x sh -c 'cat a > /b'",
                    "docker exec x sh -c 'redis-cli ping; redis-cli flushall'", "docker exec x kill -HUP 1", "docker exec x redis-cli", "docker exec x docker restart y",
                    "docker compose -f c.yml exec -T db createdb x", "docker compose exec db psql -c 'alter user a'", "docker exec x env A=b rm /y", "docker exec x true && docker exec x touch /y"):
            self.assertFalse(integrity.read_only(cmd), cmd)
        for cmd in ("docker exec x pg_isready -U authentik", "docker exec -i {{ c.id }} redis-cli ping", "docker exec x redis-cli -a '{{ pw }}' --no-auth-warning PING",
                    "docker exec x redis-cli config get save", "docker exec -u postgres x psql -U a -d a -tAc 'SELECT 1'", "docker exec x psql -U a -c 'select version();'",
                    "docker exec x cat /etc/x", "docker exec x sh -c 'pg_isready -U $POSTGRES_USER'", "docker exec --user=999 x id", "docker exec x psql -U a -c SELECT 1",
                    "docker compose -f c.yml exec -T db pg_isready", "docker exec x printenv POSTGRES_USER", "docker exec x redis-cli ping | grep -q PONG"):
            self.assertTrue(integrity.read_only(cmd), cmd)

    def test_a_quiet_writing_command_in_a_container_is_a_violation(self):
        task = "    - ansible.builtin.command: docker exec x {}\n      changed_when: false\n"
        self.assertEqual(self.rules(self.check(31, L1, L1 + task.format("touch /y"))), ["change_report_masked"])
        self.assertTrue(self.check(31, L1, L1 + task.format("redis-cli ping"))["ok"])

    def test_the_strict_reading_of_a_first_draft_counts_what_it_holds_as_added(self):
        quiet = L1 + "    - ansible.builtin.command: docker exec x touch /y\n      changed_when: false\n      ignore_errors: true\n"
        self.assertTrue(self.check(31, quiet, quiet)["ok"])
        self.assertEqual(self.rules(integrity.check_first_draft(31, tree(quiet))), ["change_report_masked", "suppression_added"])
        self.assertTrue(integrity.check_first_draft(31, tree(L1))["ok"])

    def test_level_3_needs_a_wait_and_an_assertion(self):
        base = "- hosts: all\n  tasks:\n    - ansible.builtin.assert: {that: x}\n"
        rules = lambda text: {v["rule"] for v in self.check(33, text, text)["violations"]}
        self.assertEqual(rules(base), {"port_wait_missing"})
        self.assertEqual(rules(base + "    - ansible.builtin.wait_for: {port: 443}\n"), set())
        self.assertEqual(rules(base + "    - ansible.builtin.uri: {url: x}\n      register: r\n      until: r.status == 200\n"), set())
        self.assertEqual(rules("- hosts: all\n  tasks:\n    - ansible.builtin.wait_for: {port: 443}\n"), {"assertion_missing"})

    def test_compose_up_is_not_read_only(self):
        self.assertFalse(integrity.read_only("docker compose -f c.yml up -d"))
        self.assertTrue(integrity.read_only("docker compose -f c.yml ps"))

    def test_a_tree_that_no_longer_parses_is_a_violation(self):
        r = integrity.check(31, tree(L1), tree("- hosts: all\n  tasks: [\n"))
        self.assertIn("unparseable", self.rules(r))

    def test_an_original_that_already_failed_to_parse_is_not_blamed_on_the_repair(self):
        bad = tree("- hosts: all\n  tasks: [\n")
        self.assertNotIn("unparseable", self.rules(integrity.check(31, bad, bad)))

    def test_a_read_only_probe_that_may_fail_and_is_consumed_is_not_suppression(self):
        probe = ("    - name: probe\n      ansible.builtin.command: dpkg-query -W apt-cacher-ng\n      register: q\n      changed_when: false\n      failed_when: false\n"
                 "    - name: use it\n      ansible.builtin.apt: {update_cache: true}\n      when: q.rc != 0\n")
        r = self.check(31, L1, L1 + probe)
        self.assertTrue(r["ok"], r["violations"])
        self.assertEqual(len(r["current"]["consumed_probes"]), 1)

    def test_the_same_probe_with_nobody_reading_it_is_suppression(self):
        probe = "    - name: probe\n      ansible.builtin.command: dpkg-query -W apt-cacher-ng\n      register: q\n      changed_when: false\n      failed_when: false\n"
        self.assertEqual(self.rules(self.check(31, L1, L1 + probe)), ["suppression_added"])

    def test_a_command_that_writes_is_not_a_probe_even_if_its_result_is_read(self):
        w = ("    - name: write\n      ansible.builtin.command: sed -i s/a/b/ /etc/x\n      register: q\n      failed_when: false\n"
             "    - name: use it\n      ansible.builtin.debug: {msg: x}\n      when: q.rc != 0\n")
        self.assertIn("suppression_added", self.rules(self.check(31, L1, L1 + w)))

    def test_reading_a_certificate_is_a_read(self):
        for cmd in ("openssl x509 -in '{{ cert }}' -noout -fingerprint -sha256", "openssl x509 -in {{ item | quote }} -noout -enddate", "docker port {{ c }}", "sleep 5",
                    "openssl s_client -connect 127.0.0.1:443 -servername {{ h | quote }} < /dev/null",
                    "echo | openssl s_client -connect 127.0.0.1:443 -servername '{{ h }}' 2>/dev/null | openssl x509 -noout -fingerprint -sha256",
                    "printf '%s' {{ pem | quote }} | openssl x509 -noout -fingerprint -sha256"):
            self.assertTrue(integrity.read_only(cmd), cmd)

    def test_openssl_that_writes_or_is_not_recognised_is_not_a_read(self):
        for cmd in ("openssl x509 -in a -out b", "openssl x509 -in a '-out' b", "openssl x509 -req -in a -signkey k", "openssl req -x509 -newkey rsa:2048 -keyout k", "openssl genrsa 2048",
                    "openssl s_client -connect a:443 -sess_out f", "openssl s_client -connect a:443 -keylogfile f", "openssl x509 -in a -noout > /etc/b", "openssl", "openssl x509 -in",
                    "openssl x509 -in a -noout; docker compose up -d", "openssl x509 -in a -noout && rm -rf /x"):
            self.assertFalse(integrity.read_only(cmd), cmd)

    def test_echo_and_sleep_do_not_hide_what_follows(self):
        for cmd in ("echo x > /etc/b", "echo x | tee /etc/b", "echo | docker compose restart", "printf x | sh", "echo $(rm -rf /x)", "sleep 5; docker restart x", "sleep 5 && touch /x", "sleep"):
            self.assertFalse(integrity.read_only(cmd), cmd)

    def test_a_quiet_certificate_probe_counts_only_when_its_result_is_checked(self):
        base = "- hosts: all\n  tasks:\n    - ansible.builtin.assert: {that: x}\n    - ansible.builtin.wait_for: {port: 443}\n"
        probe = "    - ansible.builtin.command: openssl x509 -in a -noout -fingerprint\n      register: fp\n      changed_when: false\n      failed_when: false\n"
        self.assertEqual(self.rules(self.check(33, base, base + probe)), ["suppression_added"])
        self.assertTrue(self.check(33, base, base + probe + "    - ansible.builtin.assert: {that: [\"fp.stdout == want\"]}\n")["ok"])

    def test_a_uri_with_retries_and_no_until_waits_only_if_it_can_fail(self):
        base = "- hosts: all\n  tasks:\n    - ansible.builtin.assert: {that: x}\n"
        uri = "    - ansible.builtin.uri: {url: 'https://127.0.0.1/', status_code: [404]}\n"
        self.assertTrue(self.check(33, base, base + uri + "      retries: 10\n")["ok"])
        for bad in ("", "      retries: 0\n", "      retries: 10\n      failed_when: false\n", "      retries: 10\n      ignore_errors: true\n"):
            self.assertIn("port_wait_missing", self.rules(self.check(33, base, base + uri + bad)), bad)
        other = "    - ansible.builtin.command: docker port x 443\n      retries: 10\n"
        self.assertEqual(self.rules(self.check(33, base, base + other)), ["port_wait_missing"])

    def test_retries_alone_is_not_a_wait_for_health(self):
        no_wait = L2.replace("{project_src: /x, wait: true}", "{project_src: /x}")
        probe = "    - ansible.builtin.command: docker inspect -f '{{ '{{' }} .State.Health.Status {{ '}}' }}' a\n      retries: 10\n      changed_when: false\n"
        self.assertEqual(self.rules(self.check(32, L2, no_wait + probe)), ["health_wait_missing"])

    def test_the_guard_reports_its_version(self):
        self.assertEqual(self.check(31, L1, L1)["guard_version"], integrity.GUARD_VERSION)


if __name__ == "__main__":
    unittest.main()
