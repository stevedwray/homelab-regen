"""The sandbox hides what it should, and each tool gets through the whole loop against a stand-in model.

python3 -m unittest discover -s harness
"""
import argparse
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import run
import sandbox
import standin
from tools import TOOLS


@unittest.skipUnless(shutil.which("bwrap"), "bwrap not installed")
class Sandbox(unittest.TestCase):
    def inside(self, script: str) -> subprocess.CompletedProcess:
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("ws/.git", "home", "sock"):
                (Path(tmp) / name).mkdir(parents=True)
            cmd = sandbox.command(Path(tmp) / "ws", Path(tmp) / "home", Path(tmp) / "sock", ["/usr/bin/sh", "-c", script])
            return subprocess.run(cmd, capture_output=True, text=True, timeout=60)

    def test_the_sandbox_starts(self):
        self.assertEqual(self.inside("touch /work/ok").returncode, 0)

    def test_the_repository_and_ssh_keys_are_not_there(self):
        for path in (run.REPO / "check.py", Path.home() / ".ssh", Path.home() / ".config", Path.home() / "git"):
            self.assertNotEqual(self.inside(f"test -e '{path}'").returncode, 0, path)

    def test_the_git_folder_is_read_only(self):
        self.assertNotEqual(self.inside("touch /work/.git/x").returncode, 0)

    def test_there_is_no_network(self):
        links = self.inside("cat /proc/net/dev").stdout.splitlines()[2:]
        self.assertEqual([line.split(":")[0].strip() for line in links], ["lo"])

    def test_links_and_nested_git_folders_are_removed_before_checking(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp)
            (workspace / ".git").mkdir()
            (workspace / "output/.git").mkdir(parents=True)
            (workspace / "output/link").symlink_to("/etc/hostname")
            self.assertEqual(sorted(run.sanitise(workspace)), ["output/.git", "output/link"])
            self.assertTrue((workspace / ".git").is_dir())


@unittest.skipUnless(shutil.which("bwrap"), "bwrap not installed")
class DryRun(unittest.TestCase):
    def loop(self, name: str):
        if name != "claude" and not shutil.which(name):
            self.skipTest(f"{name} not installed")
        server = standin.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        tmp = tempfile.mkdtemp()
        args = argparse.Namespace(temperature=0.2, reply_cap=1000, limit=180)
        result = run.one_run(Path(tmp) / "r1", "standin", TOOLS[name], 12,
                             f"http://127.0.0.1:{server.server_port}", "dry-run-key", args)
        logs = "".join(f.read_text()[-2000:] for f in sorted((Path(tmp) / "r1").glob("tool-*.log")))
        self.assertEqual(result["status"], "done", logs)
        self.assertTrue(result["gaps_file"], logs)
        self.assertEqual(len(result["rounds"]), 2, logs)
        self.assertEqual(result["stray"], [], logs)
        self.assertGreater(result["rounds"][0]["completion_tokens"], 0)
        # the fix round continues the first session, so the model sees the first prompt again
        self.assertIn("Read PACKET.md", str(server.seen[-1]["messages"]))
        self.assertTrue(all(r["max_tokens"] == 1000 for r in server.seen))
        shutil.rmtree(tmp)

    def test_aider(self):
        self.loop("aider")

    def test_opencode(self):
        self.loop("opencode")

    def test_claude(self):
        if not TOOLS["claude"].binary.is_file():
            self.skipTest("claude not installed")
        self.loop("claude")



class Baseline(unittest.TestCase):
    def test_each_known_good_output_passes_the_checker(self):
        import baseline
        found = sorted(baseline.BASELINE.glob("task-*"))
        self.assertTrue(found)
        for folder in found:
            failures, _ = baseline.check_baseline(int(folder.name.split("-")[1]))
            self.assertEqual(failures, [], folder.name)


if __name__ == "__main__":
    unittest.main()
