"""The frozen configuration must notice a change and must not be overwritten."""
import copy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import freeze  # noqa: E402


class Freeze(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.now = freeze.current()

    def test_same_configuration_has_no_difference(self):
        self.assertEqual(freeze.differences(self.now, copy.deepcopy(self.now)), [])

    def test_a_changed_file_version_or_sampling_is_named(self):
        for group, key in (("versions", "integrity_guard"), ("sampling", "temperature")):
            other = copy.deepcopy(self.now)
            other[group][key] = "changed"
            self.assertEqual(len(freeze.differences(self.now, other)), 1)
        other = copy.deepcopy(self.now)
        other["files"]["evaluator"]["ladder/accept_l2.py"] = "0"
        self.assertIn("accept_l2.py", freeze.differences(self.now, other)[0])

    def test_the_serving_command_was_found(self):
        self.assertIn("--context 131072", self.now["serving_command"])

    def test_a_frozen_file_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "c.json"
            f.write_text("{}")
            r = subprocess.run([sys.executable, str(HERE / "freeze.py"), "write", str(f)], capture_output=True, text=True)
            self.assertEqual((r.returncode, f.read_text()), (1, "{}"))


if __name__ == "__main__":
    unittest.main()
