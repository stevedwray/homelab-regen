"""The complexity counts follow their written definition."""
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import complexity  # noqa: E402
from ladder.levels import LEVELS  # noqa: E402
from speclib import column  # noqa: E402

PLAY = """
# a comment
- name: a play is not a task
  hosts: all
  vars: {a: 1}
  tasks:
    - name: look 1
      ansible.builtin.assert: {that: a}

    - name: a block is not a task
      block:
        - name: work 1
          ansible.builtin.copy: {dest: /x, content: "{{ item }}"}
          loop: [1, 2, 3]
        - name: look 2
          ansible.builtin.command: docker compose -f /x ps
        - name: work 2
          ansible.builtin.command: docker exec x touch /y
    - name: look 3
      community.docker.docker_container_info: {name: x}
    - name: work 3
      community.docker.docker_compose_v2: {project_src: /x, wait: true}
  handlers:
    - name: work 4
      ansible.builtin.service: {name: x, state: restarted}
"""


class Count(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.tree = Path(self.dir.name)
        (self.tree / "deploy.yml").write_text(textwrap.dedent(PLAY))

    def test_tasks_checks_lines_and_files(self):
        (self.tree / "templates").mkdir()
        (self.tree / "templates/c.yml").write_text("services:\n  a:\n    image: x\n\n# note\n")
        (self.tree / "GAPS.md").write_text("many\nlines\n")
        r = complexity.count(32, self.tree)
        self.assertEqual((r["tasks"], r["checks"], r["extra_checks"], r["files"], r["unparsed"]), (7, 3, 0, 2, []))
        self.assertEqual(r["check_names"], ["look 1", "look 2", "look 3"])
        self.assertEqual(r["code_lines"], 25)

    def test_extra_checks_count_from_what_the_specification_asks_for(self):
        body = textwrap.dedent(PLAY).replace("  handlers:", "".join(f"    - name: more {n}\n      ansible.builtin.uri: {{url: x}}\n" for n in range(3)) + "  handlers:")
        (self.tree / "deploy.yml").write_text(body)
        self.assertEqual([complexity.count(t, self.tree)["extra_checks"] for t in (31, 32, 33)], [3, 2, 1])

    def test_a_file_that_does_not_parse_is_named(self):
        (self.tree / "deploy.yml").write_text("- hosts: [\n")
        self.assertEqual(complexity.count(31, self.tree)["unparsed"], ["deploy.yml"])

    def test_every_required_check_stands_in_the_specification(self):
        for task, wanted in complexity.REQUIRED.items():
            service = LEVELS[task]["service"]
            facts = {"step": " | ".join(column("T", f"step({service}, _, T)")), "smoke_test": " | ".join(column("T", f"smoke_test({service}, T)"))}
            for kind, words in wanted:
                self.assertIn(words, facts[kind], task)


if __name__ == "__main__":
    unittest.main()
