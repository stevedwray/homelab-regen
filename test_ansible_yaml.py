"""Ansible's own tags are read, everything else stays as strict as yaml.safe_load."""
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parent
sys.path[:0] = [str(REPO), str(REPO / "harness")]
import ansible_yaml  # noqa: E402
import complexity  # noqa: E402
import exact_values  # noqa: E402
import integrity  # noqa: E402

TAGGED = """
- hosts: all
  tasks:
    - name: Assert the password
      ansible.builtin.assert: {that: ["pw | length > 0"]}
    - name: Write compose
      ansible.builtin.copy:
        dest: /x/docker-compose.yml
        content: !unsafe |
          services:
            postgresql:
              healthcheck: {test: [CMD, pg_isready]}
            redis:
              healthcheck: {test: [CMD, redis-cli, ping]}
    - name: Start and wait
      community.docker.docker_compose_v2: {project_src: /x, wait: true}
"""


class Tags(unittest.TestCase):
    def tree(self, text):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        (Path(folder.name) / "deploy.yml").write_text(text)
        return Path(folder.name)

    def test_values(self):
        self.assertEqual(ansible_yaml.load("a: !unsafe '{{ x }}'\nb: !unsafe [1, {c: 2}]\nd: !unsafe {e: [f]}"), {"a": "{{ x }}", "b": [1, {"c": 2}], "d": {"e": ["f"]}})
        self.assertEqual(ansible_yaml.load("a: !vault |\n  $ANSIBLE_VAULT;1.1;AES256\n  61\nb: !vault-encrypted x"), {"a": "VAULT", "b": "VAULT"})

    def test_other_tags_and_broken_yaml_are_still_refused(self):
        for text in ("a: !secret x", "a: !!python/object/apply:os.getcwd []", "a: [1"):
            with self.assertRaises(yaml.YAMLError, msg=text):
                ansible_yaml.load(text)

    def test_the_plain_loader_is_untouched(self):
        with self.assertRaises(yaml.YAMLError):
            yaml.safe_load("a: !unsafe x")

    def test_untagged_text_reads_as_before(self):
        text = TAGGED.replace("!unsafe ", "")
        self.assertEqual(list(ansible_yaml.load_all(text)), list(yaml.safe_load_all(text)))

    def test_the_tag_changes_no_verdict_and_no_count(self):
        tagged, plain = self.tree(TAGGED), self.tree(TAGGED.replace("!unsafe ", ""))
        self.assertEqual(integrity.check(32, tagged, tagged), integrity.check(32, plain, plain))
        self.assertTrue(integrity.check(32, tagged, tagged)["ok"])
        self.assertEqual(complexity.count(32, tagged), complexity.count(32, plain))
        self.assertEqual(exact_values.compare(32, tagged), exact_values.compare(32, plain))

    def test_what_the_guard_refuses_it_still_refuses_behind_a_tag(self):
        self.assertFalse(integrity.check(32, *[self.tree(TAGGED.replace(", wait: true", ""))] * 2)["ok"])
        added = self.tree(TAGGED + "      ignore_errors: true\n")
        self.assertIn("suppression_added", [v["rule"] for v in integrity.check(32, self.tree(TAGGED), added)["violations"]])


if __name__ == "__main__":
    unittest.main()
