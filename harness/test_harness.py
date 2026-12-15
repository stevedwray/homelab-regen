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

import repair
import run
import sandbox
import standin
from tools import TOOLS


@unittest.skipUnless(shutil.which("bwrap"), "bwrap not installed")
class ModelHost(unittest.TestCase):
    def test_local_host_runs_without_ssh(self):
        self.assertEqual(run.ssh("local", "echo $((2 + 3))", 10), "5\n")


class ReviewPrompt(unittest.TestCase):
    def test_invented_variables_are_only_shown_when_fed_back(self):
        line = "reads LAB_IP_X, which the packet never names (a.yml)"
        self.assertNotIn("LAB_IP_X", repair.review_prompt(3, []))
        fed = repair.review_prompt(3, ["flow record missing"], [line])
        self.assertIn(line, fed)
        self.assertIn("FAIL flow record missing", fed)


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


    def test_each_rounds_output_is_kept(self):
        if not TOOLS["claude"].binary.is_file():
            self.skipTest("claude not installed")
        server = standin.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with tempfile.TemporaryDirectory() as tmp:
            args = argparse.Namespace(temperature=0.2, reply_cap=1000, limit=180, guide=None)
            result = run.one_run(Path(tmp) / "r1", "standin", TOOLS["claude"], 12,
                                 f"http://127.0.0.1:{server.server_port}", "dry-run-key", args)
            kept = sorted(p.name for p in (Path(tmp) / "r1").glob("output-*"))
            self.assertEqual(kept, [f"output-{n}" for n in range(1, len(result["rounds"]) + 1)])
            first = Path(tmp) / "r1" / "output-1"
            self.assertTrue(any(first.rglob("*.*")), "the first attempt's files are not in the copy")

    def test_a_first_attempt_is_built_and_then_repaired_from_an_identical_copy(self):
        if not TOOLS["claude"].binary.is_file():
            self.skipTest("claude not installed")
        server = standin.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        url = f"http://127.0.0.1:{server.server_port}"
        with tempfile.TemporaryDirectory() as tmp:
            args = argparse.Namespace(temperature=0.2, reply_cap=1000, limit=180, guide=None, max_rounds=1)
            draft = Path(tmp) / "drafts" / "standin" / "task-12-r1"
            built = run.one_run(draft, "standin", TOOLS["claude"], 12, url, "dry-run-key", args)
            self.assertEqual(len(built["rounds"]), 1, "a draft gets no fix round")
            kept = repair.hashes(draft / "ws" / "output")
            done = repair.repair(draft, Path(tmp) / "repairs" / "standin" / "standin" / draft.name, "standin", url,
                                 "dry-run-key", {"temperature": 0.2, "max_tokens": 1000}, 180)
            self.assertEqual(repair.hashes(draft / "ws" / "output"), kept, "the draft was changed")
            self.assertEqual(done["before"], built["rounds"][0]["fail"])
            self.assertGreater(done["round"]["requests"], 0)
            self.assertIn("| standin | all drafts | 1 |", repair.report(Path(tmp)))
        self.assertTrue(any("Another builder wrote" in str(r["messages"]) for r in server.seen))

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

    def test_loop_guard_ends_a_turn_that_ignores_it_and_the_fix_round_still_runs(self):
        if not TOOLS["claude"].binary.is_file():
            self.skipTest("claude not installed")
        server = standin.start()
        server.repeat = "ignore"
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with tempfile.TemporaryDirectory() as tmp:
            args = argparse.Namespace(temperature=0.2, reply_cap=1000, limit=180, guide=None, loop_guard=True)
            result = run.one_run(Path(tmp) / "r1", "standin", TOOLS["claude"], 12,
                                 f"http://127.0.0.1:{server.server_port}", "dry-run-key", args)
        self.assertEqual(result["status"], "done", result)
        self.assertEqual(result["ended_turns"], 2, result)
        self.assertEqual([r["requests"] for r in result["rounds"]], [6, 6], result)

    def test_fresh_recovery_starts_a_new_session_after_the_guard_ends_a_turn(self):
        if not TOOLS["claude"].binary.is_file():
            self.skipTest("claude not installed")
        server = standin.start()
        server.repeat = "ignore"
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with tempfile.TemporaryDirectory() as tmp:
            args = argparse.Namespace(temperature=0.2, reply_cap=1000, limit=180, guide=None, loop_guard=True,
                                      fresh_recovery=True)
            result = run.one_run(Path(tmp) / "r1", "standin", TOOLS["claude"], 12,
                                 f"http://127.0.0.1:{server.server_port}", "dry-run-key", args)
        self.assertEqual([r["kind"] for r in result["rounds"]], ["first", "recovery", "recovery"], result)
        self.assertEqual([r["ended_by_guard"] for r in result["rounds"]], [True, True, True], result)
        opening = [r["messages"] for r in server.seen if "earlier attempt" in str(r["messages"])
                   and not any(m["role"] == "assistant" for m in r["messages"])]
        self.assertTrue(opening, "no recovery request without history")


class LoopGuard(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.script = shutil.copy(Path(__file__).resolve().parent / "loop_guard.py", self.tmp.name)
        self.project = Path(self.tmp.name) / "project"
        self.project.mkdir()

    def hook(self, event="PreToolUse", tool="Bash", **given):
        run_ = subprocess.run([sys.executable, self.script], capture_output=True, text=True,
                              input=json.dumps({"hook_event_name": event, "tool_name": tool, "tool_input": given}),
                              env={"CLAUDE_PROJECT_DIR": str(self.project), "PATH": "/usr/bin"})
        if '"continue": false' in run_.stdout:
            return "end"
        return {0: "run", 2: "block"}[run_.returncode]

    def test_identical_calls_are_blocked_then_the_turn_is_ended(self):
        got = [self.hook(command="ls", description=str(n)) for n in range(6)]
        self.assertEqual(got, ["run", "run", "run", "block", "block", "end"])
        self.assertEqual(self.hook(command="ls -l"), "run")
        self.assertEqual(self.hook("UserPromptSubmit"), "run")
        self.assertEqual(self.hook(command="ls"), "run")

    def test_a_new_file_change_allows_the_same_check_again(self):
        for n in range(3):
            self.hook(command="ls")
        self.assertEqual(self.hook(tool="Write", file_path="a", content="1"), "run")
        self.assertEqual(self.hook(command="ls"), "run")

    def test_varied_calls_with_no_output_change_are_warned_then_ended(self):
        (self.project / "output").mkdir()
        got = [self.hook(command=f"probe {n}") for n in range(70)]
        self.assertEqual((got[:44], got[44], got[45:69], got[69]), (["run"] * 44, "block", ["run"] * 24, "end"))

    def test_calls_made_at_the_same_time_do_not_garble_the_counts(self):
        (self.project / "output").mkdir()
        (self.project / "output" / "big").write_bytes(b"x" * 3_000_000)   # widens the gap between read and write
        env = {"CLAUDE_PROJECT_DIR": str(self.project), "PATH": "/usr/bin"}
        running = []
        for n in range(30):
            process = subprocess.Popen([sys.executable, self.script], stdin=subprocess.PIPE, env=env, text=True,
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            process.stdin.write(json.dumps({"hook_event_name": "PreToolUse", "tool_name": "Bash",
                                            "tool_input": {"command": f"probe {n}"}}))
            running.append(process)
        for process in running:
            process.stdin.close()
        self.assertEqual({process.wait() for process in running}, {0})
        state = json.loads((Path(self.tmp.name) / "loop-guard.json").read_text())
        self.assertEqual((state["since"], len(state["counts"])), (30, 30))

    def test_a_garbled_state_file_does_not_switch_the_guard_off(self):
        (Path(self.tmp.name) / "loop-guard.json").write_text('{"blocked": 0}tail')
        got = [self.hook(command="ls") for _ in range(4)]
        self.assertEqual(got, ["run", "run", "run", "block"])

    def test_documentation_lookups_do_not_count_toward_a_stall(self):
        (self.project / "output").mkdir()
        got = [self.hook(tool="mcp__vendor-docs__search_vendor_docs", query=f"q{n}") for n in range(59)]
        self.assertEqual(set(got), {"run"})
        self.assertEqual([self.hook(command=f"probe {n}") for n in range(44)], ["run"] * 44)
        self.assertEqual(self.hook(command="probe 44"), "block")      # the stall count started from the first command

    def test_lookups_have_their_own_limit_and_repeats_are_still_blocked(self):
        got = [self.hook(tool="mcp__vendor-docs__get_document", file_path=f"vendor/a/{n}.md") for n in range(63)]
        self.assertEqual((got[:60], got[60], got[61], got[62]), (["run"] * 60, "block", "block", "end"))
        self.assertEqual(self.hook("UserPromptSubmit"), "run")
        same = [self.hook(tool="mcp__vendor-docs__search_vendor_docs", query="x") for _ in range(4)]
        self.assertEqual(same, ["run", "run", "run", "block"])

    def test_a_change_to_the_output_restarts_the_stall_count(self):
        (self.project / "output").mkdir()
        for n in range(44):
            self.hook(command=f"probe {n}")
        (self.project / "output" / "a").write_text("1")
        self.assertEqual({self.hook(command=f"more {n}") for n in range(40)}, {"run"})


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
