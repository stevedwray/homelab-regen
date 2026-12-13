"""The sandbox hides what it should, and each tool gets through the whole loop against a stand-in model.

python3 -m unittest discover -s harness
"""
import argparse
import sys
import json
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
    def loop(self, name: str, guide: Path | None = None):
        if name != "claude" and not shutil.which(name):
            self.skipTest(f"{name} not installed")
        server = standin.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        tmp = tempfile.mkdtemp()
        args = argparse.Namespace(temperature=0.2, reply_cap=1000, limit=180, guide=guide)
        result = run.one_run(Path(tmp) / "r1", "standin", TOOLS[name], 12,
                             f"http://127.0.0.1:{server.server_port}", "dry-run-key", args)
        logs = "".join(f.read_text()[-2000:] for f in sorted((Path(tmp) / "r1").glob("tool-*.log")))
        self.assertEqual(result["status"], "done", logs)
        self.assertTrue(result["gaps_file"], logs)
        self.assertEqual(len(result["rounds"]), 2, logs)
        self.assertEqual(result["stray"], [], logs)
        # the harness's own files must not be reported to the builder as its mistakes
        self.assertEqual([f for r in result["rounds"] for f in r["fail"] if "written outside" in f], [], logs)
        self.assertGreater(result["rounds"][0]["completion_tokens"], 0)
        # the fix round continues the first session, so the model sees the first prompt again
        self.assertIn("Read PACKET.md", str(server.seen[-1]["messages"]))
        self.assertTrue(all(r["max_tokens"] == 1000 for r in server.seen))
        shutil.rmtree(tmp)
        return server

    def test_aider(self):
        self.loop("aider")

    def test_opencode(self):
        self.loop("opencode")

    def test_claude(self):
        if not TOOLS["claude"].binary.is_file():
            self.skipTest("claude not installed")
        self.loop("claude")

    def test_claude_reads_the_guide(self):
        if not TOOLS["claude"].binary.is_file():
            self.skipTest("claude not installed")
        server = self.loop("claude", guide=Path(__file__).resolve().parent / "guides" / "builder.md")
        self.assertIn("Mistakes to avoid", str(server.seen[0]))


    def test_loop_guard_reaches_the_model(self):
        if not TOOLS["claude"].binary.is_file():
            self.skipTest("claude not installed")
        server = standin.start()
        server.repeat = True
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with tempfile.TemporaryDirectory() as tmp:
            args = argparse.Namespace(temperature=0.2, reply_cap=1000, limit=180, guide=None, loop_guard=True)
            result = run.one_run(Path(tmp) / "r1", "standin", TOOLS["claude"], 12,
                                 f"http://127.0.0.1:{server.server_port}", "dry-run-key", args)
        self.assertGreaterEqual(result["blocked_calls"], 1, result)
        self.assertIn("Blocked: you have already run", str(server.seen[-1]["messages"]))


class LoopGuard(unittest.TestCase):
    def test_refuses_the_fourth_identical_call_until_a_file_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            script = shutil.copy(Path(__file__).resolve().parent / "loop_guard.py", tmp)

            def code(name, **given):
                return subprocess.run([sys.executable, script], input=json.dumps({"tool_name": name, "tool_input": given}),
                                      capture_output=True, text=True).returncode

            self.assertEqual([code("Bash", command="ls", description=str(n)) for n in range(4)], [0, 0, 0, 2])
            self.assertEqual(code("Bash", command="ls -l"), 0)
            self.assertEqual(code("Write", file_path="a", content="1"), 0)
            self.assertEqual(code("Bash", command="ls"), 0)
            # writing the same content again is not a change, and is itself refused in the end
            self.assertEqual([code("Write", file_path="a", content="1") for n in range(3)], [0, 0, 2])


class Baseline(unittest.TestCase):
    def test_each_known_good_output_passes_the_checker(self):
        import baseline
        found = sorted(baseline.BASELINE.glob("task-*"))
        self.assertTrue(found)
        for folder in found:
            failures, _ = baseline.check_baseline(int(folder.name.split("-")[1]))
            self.assertEqual(failures, [], folder.name)


class AnsibleScan(unittest.TestCase):
    def scan(self, text: str) -> list[str]:
        import ansible_scan
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "playbooks" / "p.yml"
            f.parent.mkdir()
            f.write_text(text)
            return ansible_scan.scan(Path(tmp))

    def test_keyword_inside_module_arguments_is_found(self):
        found = self.scan("- hosts: all\n  tasks:\n    - name: x\n      ansible.builtin.copy:\n        register: r\n        dest: /a\n        no_log: true\n")
        self.assertEqual(len(found), 1)
        self.assertIn("no_log, register", found[0])

    def test_role_inside_tasks_is_found(self):
        found = self.scan("- hosts: all\n  tasks:\n    - role: unattended_upgrades\n")
        self.assertEqual(len(found), 1)

    def test_correct_playbook_and_include_role_vars_are_clean(self):
        self.assertEqual(self.scan("- hosts: all\n  tasks:\n    - name: x\n      ansible.builtin.copy:\n        dest: /a\n      register: r\n"
                                    "      no_log: true\n    - name: y\n      ansible.builtin.include_role:\n        name: z\n        tags: [a]\n"
                                    "    - name: w\n      ansible.builtin.wait_for:\n        delay: 1\n"), [])

    def test_block_contents_are_scanned(self):
        found = self.scan("- hosts: all\n  tasks:\n    - block:\n        - name: x\n          ansible.builtin.copy:\n            when: a\n")
        self.assertEqual(len(found), 1)


class ExtraChecks(unittest.TestCase):
    def test_env_name_absent_from_the_packet_is_reported(self):
        import extra_checks
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "p.yml").write_text("a: \"{{ lookup('env', 'LAB_PROXY_URL') }}\"\nb: \"{{ lookup('env', 'KNOWN_2') }}\"\n")
            found = extra_checks.invented_env(Path(tmp), "secret_variable(x, y, 'KNOWN_2').")
        self.assertEqual(len(found), 1)
        self.assertIn("LAB_PROXY_URL", found[0])

    def test_syntax_is_not_run_without_a_target(self):
        import extra_checks
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIsNone(extra_checks.syntax(Path(tmp), None))


if __name__ == "__main__":
    unittest.main()
