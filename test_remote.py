"""Tests of the workstation-orchestrated repair transport (harness/remote.py, harness/repair_step.py). A stub stands in for ssh and for the model:
no network, no model, no guest."""
import json
import re
import shutil
import subprocess
import tempfile
import unittest
from io import BytesIO
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent / "harness"))
import remote  # noqa: E402
import repair_step  # noqa: E402

HARNESS = Path(__file__).resolve().parent / "harness"


class FakeFramework:
    """Plays the Framework: keeps the files it is sent, 'repairs' by appending a line, and serves the result back."""

    def __init__(self, fail_step=False):
        self.calls, self.files, self.fail_step = [], {}, fail_step

    def __call__(self, argv, stdin=None, timeout=0):
        cmd = argv[-1]
        self.calls.append(cmd)
        if "tar -x -C" in cmd:
            remote.untar_to(stdin, root := Path(tempfile.mkdtemp()))
            self.files["round"] = root
            return subprocess.CompletedProcess(argv, 0, b"", b"")
        if "repair_step.py" in cmd:
            if self.fail_step:
                return subprocess.CompletedProcess(argv, 3, b"", b"boom")
            root = self.files["round"]
            out = root / "out"
            shutil.copytree(root / "in/tree", out / "tree")
            (out / "tree/deploy.yml").write_text((out / "tree/deploy.yml").read_text() + "# repaired\n")
            (out / "info.json").write_text(json.dumps({"requests": 3, "exit_status": 0}))
            return subprocess.CompletedProcess(argv, 0, b"", b"")
        if "tar -c -C" in cmd:
            return subprocess.CompletedProcess(argv, 0, remote.tar_dir(self.files["round"] / "out"), b"")
        if "repair-session.sh" in cmd:
            return subprocess.CompletedProcess(argv, 0, b"", b"")
        raise AssertionError(cmd)


class Transport(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        (self.tmp / "cand").mkdir()
        (self.tmp / "cand/deploy.yml").write_text("- hosts: all\n")
        self.round = self.tmp / "loop/D1/round-01"
        self.round.mkdir(parents=True)

    def test_round_trip_returns_the_repaired_tree_and_info(self):
        fw = FakeFramework()
        repairer = remote.make_remote_repairer(["ssh", "fw"], "/base", 31, "m", "p", runner=fw)
        tree, info = repairer(self.round, self.tmp / "cand", "FB", "HIST", None)
        self.assertTrue((tree / "deploy.yml").read_text().endswith("# repaired\n"))
        self.assertEqual(info["transport"], "remote")
        self.assertEqual((self.tmp / "cand/deploy.yml").read_text(), "- hosts: all\n")      # the original is untouched
        sent = fw.files["round"]
        self.assertEqual((sent / "in/FEEDBACK.md").read_text(), "FB")
        self.assertEqual({p.relative_to(sent).as_posix() for p in sent.rglob("*") if p.is_file() and "out" not in p.relative_to(sent).parts},
                         {"in/tree/deploy.yml", "in/FEEDBACK.md", "in/HISTORY.md"})          # nothing else is sent

    def test_forbidden_names_stop_the_bundle_before_anything_is_sent(self):
        (self.tmp / "cand/reference").mkdir()
        fw = FakeFramework()
        with self.assertRaisesRegex(RuntimeError, "isolation"):
            remote.make_remote_repairer(["ssh", "fw"], "/base", 31, "m", "p", runner=fw)(self.round, self.tmp / "cand", "", "", None)
        self.assertEqual(fw.calls, [])

    def test_a_failing_step_raises_and_does_not_fetch(self):
        fw = FakeFramework(fail_step=True)
        with self.assertRaisesRegex(RuntimeError, "repair step failed"):
            remote.make_remote_repairer(["ssh", "fw"], "/base", 31, "m", "p", runner=fw)(self.round, self.tmp / "cand", "", "", None)
        self.assertFalse(any("tar -c -C" in c for c in fw.calls))

    def test_unsafe_archive_members_are_refused(self):
        import tarfile
        buf = BytesIO()
        with tarfile.open(fileobj=buf, mode="w") as tf:
            data = b"x"
            ti = tarfile.TarInfo("../escape.txt")
            ti.size = 1
            tf.addfile(ti, BytesIO(data))
        with self.assertRaises(RuntimeError):
            remote.untar_to(buf.getvalue(), self.tmp / "dest")
        buf = BytesIO()
        with tarfile.open(fileobj=buf, mode="w") as tf:
            ti = tarfile.TarInfo("link")
            ti.type = tarfile.SYMTYPE
            ti.linkname = "/etc/passwd"
            tf.addfile(ti)
        with self.assertRaises(RuntimeError):
            remote.untar_to(buf.getvalue(), self.tmp / "dest2")

    def test_session_always_stops(self):
        calls = []

        def runner(argv, stdin=None, timeout=0):
            calls.append(argv[-1].split()[-1])
            return subprocess.CompletedProcess(argv, 1 if calls == ["start"] else 0, b"", b"x")
        with self.assertRaises(RuntimeError):
            with remote.RemoteSession(["ssh", "fw"], runner):
                pass
        self.assertEqual(calls, ["start", "stop"])                                         # a failed start still restores
        calls.clear()
        with self.assertRaises(KeyError):
            with remote.RemoteSession(["ssh", "fw"], lambda a, stdin=None, timeout=0: calls.append(a[-1].split()[-1]) or subprocess.CompletedProcess(a, 0, b"", b"")):
                raise KeyError("loop failed")
        self.assertEqual(calls, ["start", "stop"])                                         # a failed loop still restores


class FrameworkSide(unittest.TestCase):
    def test_step_writes_the_output_and_info_with_a_stub_model(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        (tmp / "in/tree").mkdir(parents=True)
        (tmp / "in/tree/deploy.yml").write_text("a\n")
        (tmp / "in/FEEDBACK.md").write_text("fb")
        (tmp / "in/HISTORY.md").write_text("h")

        def stub(round_dir, tree_in, fb, history, _run):
            self.assertEqual((fb, history), ("fb", "h"))
            out = round_dir / "session-output"
            shutil.copytree(tree_in, out)
            (out / "deploy.yml").write_text("b\n")
            return out, {"requests": 1}
        info = repair_step.step(tmp, 31, "m", "p", 60, None, repairer=stub)
        self.assertEqual(info, {"requests": 1})
        self.assertEqual((tmp / "out/tree/deploy.yml").read_text(), "b\n")
        self.assertEqual(json.loads((tmp / "out/info.json").read_text()), {"requests": 1})


class SameConditionsAsTheDrafts(unittest.TestCase):
    def test_gufo_flags_match_run_sh(self):
        flags = lambda path: re.search(r"gufo serve (.*?) >", (HARNESS / path).read_text()).group(1).replace('"$D/serve.log"', "")  # noqa: E731
        self.assertEqual(flags("arms/run.sh").split(), flags("arms/repair-session.sh").split())

    def test_the_restore_request_goes_where_run_sh_sends_it_and_a_failed_restore_is_an_error(self):
        """The pilot found the restore posting to /v1/ (a 404), so nothing was reloaded and nothing said so."""
        endpoint = lambda path: re.search(r"localhost:8099(/v1/[a-z/]*)", (HARNESS / path).read_text()).group(1)  # noqa: E731
        self.assertEqual(endpoint("arms/repair-session.sh"), endpoint("arms/run.sh"))
        self.assertEqual(endpoint("arms/repair-session.sh"), "/v1/chat/completions")
        text = (HARNESS / "arms/repair-session.sh").read_text()
        self.assertIn('[ "$code" = 200 ] ||', text)
        self.assertIn("was not restored", text)


if __name__ == "__main__":
    unittest.main()
