"""The generated files satisfy the checker, and agree with the baselines written by hand from the same spec.
Passing says the generator and checker read the facts alike; only the baseline comparison is independent of both."""
import tempfile
import unittest
from pathlib import Path

import yaml

import check
import generate
import packet
from speclib import TASKS

# left to a person or a model on purpose
PROSE = ("(contract)", "(smoke test)", "(playbook)", "(gap list)")


def write(files: dict, out: Path) -> None:
    for name, body in files.items():
        (out / name).parent.mkdir(parents=True, exist_ok=True)
        (out / name).write_text(body)


class Generated(unittest.TestCase):
    def test_only_the_prose_files_are_reported(self):
        for task in (5, 9):
            with self.subTest(task=task), tempfile.TemporaryDirectory() as tmp:
                work = Path(tmp) / "work"
                packet.make_workspace(task, work)
                out = work / f"output/task-{task:02d}"
                write(generate.generate(TASKS[task][0], task)[0], out)
                failures, _ = check.check(out, str(task))
                self.assertEqual([], [f for f in failures if not any(p in f for p in PROSE)])

    def test_guest_definitions_match_the_hand_written_baselines(self):
        for task in (1, 7, 12):
            files = generate.generate(TASKS[task][0], task)[0]
            baseline = Path(__file__).parent / f"harness/baseline/task-{task:02d}"
            for path in baseline.rglob("stack.yaml"):
                with self.subTest(task=task):
                    name = str(path.relative_to(baseline))
                    self.assertEqual(yaml.safe_load(path.read_text()), yaml.safe_load(files[name]))


if __name__ == "__main__":
    unittest.main()
