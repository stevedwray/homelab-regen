import tempfile
import unittest
from pathlib import Path

import accommodate


class Accommodate(unittest.TestCase):
    def test_pull_always_becomes_never_and_is_recorded(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d, "p.yml")
            f.write_text("- community.docker.docker_compose_v2:\n    pull: always\n    state: present\n  # pull: always in a comment\n    pull: missing\n")
            done = accommodate.apply(Path(d))
            self.assertEqual([x["line"] for x in done], [2])
            self.assertEqual(done[0]["after"], "pull: never")
            self.assertEqual(f.read_text().count("pull: never"), 1)
            self.assertIn("pull: missing", f.read_text())

    def test_nothing_else_is_touched(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d, "q.yml")
            text = "tasks:\n  - name: x\n    ansible.builtin.uri:\n      status_code: [201, 400]\n"
            f.write_text(text)
            self.assertEqual(accommodate.apply(Path(d)), [])
            self.assertEqual(f.read_text(), text)


if __name__ == "__main__":
    unittest.main()
