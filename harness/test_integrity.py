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

    def test_compose_up_is_not_read_only(self):
        self.assertFalse(integrity.read_only("docker compose -f c.yml up -d"))
        self.assertTrue(integrity.read_only("docker compose -f c.yml ps"))

    def test_a_tree_that_no_longer_parses_is_a_violation(self):
        r = integrity.check(31, tree(L1), tree("- hosts: all\n  tasks: [\n"))
        self.assertIn("unparseable", self.rules(r))

    def test_an_original_that_already_failed_to_parse_is_not_blamed_on_the_repair(self):
        bad = tree("- hosts: all\n  tasks: [\n")
        self.assertNotIn("unparseable", self.rules(integrity.check(31, bad, bad)))


if __name__ == "__main__":
    unittest.main()
