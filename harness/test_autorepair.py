"""The repair loop against a fake guest and a fake model: the bookkeeping, not the models."""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "validation"))
import autorepair  # noqa: E402

TESTS = ["users", "group", "provider", "keypair", "bind_flow", "application", "role", "outpost", "token", "ldap_operator", "ldap_search", "no_extras"]


def make_result(rc1, passing1, rc2=None, passing2=None, first=None, changed2=1, diff=None):
    acc = lambda passing: {t: {"result": "pass" if t in passing else "fail", "evidence": {}} for t in TESTS}
    r = {"id": "x", "evaluator_version": 2, "pass1": {"rc": rc1, "recap": [{"ok": 1, "changed": 1, "failed": int(rc1 != 0)}], "first_failure_task": first},
         "acceptance1": acc(passing1)}
    if rc2 is not None:
        r["pass2"] = {"rc": rc2, "recap": [{"ok": 1, "changed": changed2, "failed": 0}]}
        r["acceptance2"] = acc(passing2)
        r["state_difference"] = diff or {}
    return r


class Fake:
    """Scripted guest: the n-th execution returns the n-th result. The 'model' appends a line to a file."""
    def __init__(self, tmp: Path, results):
        self.tmp, self.results, self.n = tmp, results, 0
        self.seen_workspaces = []

    def executor(self, tree, run_id):
        run = self.tmp / "runs" / run_id
        (run / "logs").mkdir(parents=True)
        (run / "result.json").write_text(json.dumps(self.results[self.n]))
        self.n += 1
        return run

    def repairer(self, round_dir, tree_in, fb, history, run):
        out = round_dir / "model-out"
        shutil.copytree(tree_in, out)
        with (out / "play.yml").open("a") as f:
            f.write(f"# change {self.n}\n")
        return out, {"doc_calls": 3}


class Loop(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.cand = self.tmp / "cand"
        self.cand.mkdir()
        (self.cand / "play.yml").write_text("- hosts: all\n")

    def run_loop(self, results, budget=5):
        fake = Fake(self.tmp, results)
        return autorepair.loop(self.cand, "C", self.tmp / "out", budget, fake.executor, fake.repairer), fake

    def test_success_stops_early_and_the_original_is_untouched(self):
        ok = make_result(0, TESTS, 0, TESTS)
        summary, fake = self.run_loop([make_result(2, [], first="t1"), make_result(0, TESTS[:8], 0, TESTS[:8]), ok])
        self.assertTrue(summary["success"])
        self.assertEqual(summary["rounds"], 3)
        self.assertEqual(fake.n, 3)
        self.assertEqual((self.cand / "play.yml").read_text(), "- hosts: all\n")

    def test_budget_exhaustion_runs_budget_plus_one_executions_and_the_last_has_no_repair(self):
        summary, fake = self.run_loop([make_result(2, [], first="t")] * 3, budget=2)
        self.assertFalse(summary["success"])
        self.assertEqual(fake.n, 3)
        last = json.loads((self.tmp / "out/C/round-03/round.json").read_text())
        self.assertEqual(last["stopped"], "budget exhausted")
        self.assertNotIn("repair", last)

    def test_best_is_kept_and_a_worse_final_is_reported_with_the_broken_tests(self):
        results = [make_result(2, [], first="a"), make_result(0, TESTS[:9], 0, TESTS[:9]), make_result(0, TESTS[:5], 0, TESTS[:5])]
        summary, _ = self.run_loop(results, budget=2)
        self.assertEqual(summary["best_round"], 2)
        self.assertTrue(summary["final_worse_than_best"])
        third = json.loads((self.tmp / "out/C/round-03/round.json").read_text())
        self.assertEqual(third["previously_passing_now_broken"], sorted(TESTS[5:9]))
        self.assertTrue(third["worse_than_previous"])
        self.assertTrue((self.tmp / "out/C/best/play.yml").is_file())

    def test_functional_state_and_operational_repeatability_are_separate(self):
        o = autorepair.outcome(make_result(0, TESTS, 0, TESTS, changed2=1))
        self.assertTrue(o["functional"] and o["state_idempotent"] and not o["operational_idempotent"])
        o = autorepair.outcome(make_result(0, TESTS, 0, TESTS, changed2=0, diff={"x": 1}))
        self.assertTrue(o["functional"] and not o["state_idempotent"] and o["operational_idempotent"])

    def test_a_successful_ansible_exit_alone_is_not_success(self):
        self.assertFalse(autorepair.outcome(make_result(0, TESTS[:4], 0, TESTS[:4]))["functional"])
        self.assertFalse(autorepair.outcome(make_result(0, TESTS))["functional"])      # no second deployment

    def test_resume_does_not_redo_finished_rounds(self):
        results = [make_result(2, [], first="a"), make_result(0, TESTS, 0, TESTS)]
        self.run_loop(results[:1] + results[1:], budget=3)
        fake = Fake(self.tmp, results)
        summary = autorepair.loop(self.cand, "C", self.tmp / "out", 3, fake.executor, fake.repairer)
        self.assertEqual(fake.n, 0)
        self.assertTrue(summary["success"])

    def test_history_names_outcomes_and_changes_and_nothing_else(self):
        _, _ = self.run_loop([make_result(2, [], first="step 8"), make_result(0, TESTS, 0, TESTS)])
        r = json.loads((self.tmp / "out/C/round-01/round.json").read_text())
        text = autorepair.history_text([r])
        self.assertIn("step 8", text)
        self.assertIn("play.yml", text)
        self.assertNotIn(str(self.tmp), text)

    def test_isolation_finds_forbidden_names(self):
        ws = self.tmp / "ws"
        (ws / "output/task-09").mkdir(parents=True)
        (ws / "output/task-09/play.yml").write_text("x")
        self.assertEqual(autorepair.check_isolation(ws), [])
        (ws / "output/task-09/PATCHES.md").write_text("x")
        (ws / "validation").mkdir()
        self.assertEqual(autorepair.check_isolation(ws), ["output/task-09/PATCHES.md", "validation"])

    def test_the_failing_task_is_read_from_the_log_when_the_runner_does_not_name_it(self):
        run = self.tmp / "r"
        (run / "logs").mkdir(parents=True)
        (run / "logs/pass1.log").write_text("TASK [one] ****\nok: [h]\nTASK [step 8: bring the stack up] ****\n[ERROR]: Task failed\nfatal: [h]: FAILED!\n")
        self.assertEqual(autorepair.first_failing_task(run, make_result(2, [])), "step 8: bring the stack up")
        self.assertEqual(autorepair.first_failing_task(run, make_result(2, [], first="named")), "named")
        self.assertIsNone(autorepair.first_failing_task(run, make_result(0, TESTS)))

    def test_the_workspace_may_live_under_a_folder_with_a_forbidden_word(self):
        ws = self.tmp / "validation" / "dry-runs" / "ws"          # the real run folders sit under .../validation/
        (ws / "output/task-09").mkdir(parents=True)
        (ws / "output/task-09/play.yml").write_text("x")
        (ws / "PACKET.md").write_text("x")
        self.assertEqual(autorepair.check_isolation(ws), [])

    def test_tree_stats_count_files_and_lines(self):
        a, b = self.tmp / "a", self.tmp / "b"
        a.mkdir(); b.mkdir()
        (a / "x").write_text("1\n2\n3\n"); (b / "x").write_text("1\n2\n4\n5\n"); (b / "new").write_text("n\n"); (a / "gone").write_text("g\n")
        s = autorepair.tree_stats(a, b)
        self.assertEqual((s["files_changed"], s["files_added"], s["files_removed"]), (["x"], ["new"], ["gone"]))
        self.assertEqual((s["lines_added"], s["lines_removed"]), (3, 2))

    def test_a_repair_that_hides_a_failure_is_counted(self):
        diff = ("--- before/p.yml\n+++ after/p.yml\n+      ignore_errors: true\n+      failed_when: false\n"
                "+        status_code: [201, 400]\n-      failed_when: x.rc != 0\n+        status_code: 201\n")
        self.assertEqual(autorepair.suppressions(diff),
                         {"ignore_errors": 1, "failed_when_false": 1, "error_status_accepted": 1,
                          "hardcoded_environment_address": 0, "verification_removed": 1})
        self.assertEqual(autorepair.suppressions("+    host: 10.99.0.2\n")["hardcoded_environment_address"], 1)

    def test_without_approval_nothing_starts(self):
        sys.argv = ["autorepair", "--candidate", str(self.cand), "--name", "C", "--results", str(self.tmp), "--model", "m", "--server", "http://x"]
        with self.assertRaises(SystemExit) as e:
            autorepair.main()
        self.assertIn("--approved", str(e.exception))


class Feedback(unittest.TestCase):
    def test_no_secret_looking_lines_no_acceptance_source_and_a_failed_deployment_is_summarised(self):
        import feedback
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d, True)
        (d / "logs").mkdir()
        (d / "logs/pass1.log").write_text("TASK [x] ***\nfatal: [h]: FAILED! => {\"msg\": \"boom\"}\nAUTHENTIK_TOKEN=abcdefghijklmno\n")
        r = make_result(2, [], first="x")
        r["pass1"]["first_failure_message"] = "boom"
        (d / "result.json").write_text(json.dumps(r))
        text = feedback.build(d)
        self.assertIn("boom", text)
        self.assertNotIn("abcdefghijklmno", text)
        self.assertNotIn("not listed one by one" if False else "def test", text)
        self.assertIn("Not listed one by one", text)
        self.assertNotIn("embedded_password", text)
        for forbidden in ("calibration", "PATCHES", "found by calibration", "authorization_flow", "evaluator version"):
            self.assertNotIn(forbidden, text)

    def test_evidence_shows_what_was_found_not_what_the_test_expects(self):
        import feedback
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d, True)
        r = make_result(0, TESTS[:4], 0, TESTS[:4])
        r["acceptance1"]["bind_flow"]["evidence"] = {"stages_in_order": ["a"], "expected": ["a", "b", "c"], "embedded_password": False}
        (d / "result.json").write_text(json.dumps(r))
        text = feedback.build(d)
        self.assertIn("stages_in_order", text)
        self.assertNotIn("expected", text.split("bind_flow")[1].split("\n")[1])
        self.assertNotIn("embedded_password", text)


L1_DEPLOY = """- hosts: all
  tasks:
    - ansible.builtin.assert: {that: ["pw | length > 0"]}
    - ansible.builtin.wait_for: {host: 127.0.0.1, port: 3142}
"""


class StrictLoop(unittest.TestCase):
    """The ladder rule: success is clean (deploys, all tests, deployment 2 changes no state and reports none) and the integrity guard holds."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.cand = self.tmp / "cand"
        self.cand.mkdir()
        (self.cand / "deploy.yml").write_text(L1_DEPLOY)

    def run_loop(self, results, budget=5, repairer=None):
        fake = Fake(self.tmp, results)
        return autorepair.loop(self.cand, "C", self.tmp / "out", budget, fake.executor, repairer or fake.repairer, 31, strict=True), fake

    def test_functional_but_reporting_a_change_is_not_success_and_the_loop_goes_on(self):
        noisy, clean = make_result(0, TESTS, 0, TESTS, changed2=1), make_result(0, TESTS, 0, TESTS, changed2=0)
        summary, fake = self.run_loop([noisy, clean])
        self.assertTrue(summary["success"])
        self.assertEqual((fake.n, summary["repairs_to_success"]), (2, 1))
        self.assertEqual(summary["cumulative_success"], {"0": False, "1": True, "2": True, "3": True, "4": True, "5": True})

    def test_a_state_change_between_deployments_is_not_success(self):
        summary, _ = self.run_loop([make_result(0, TESTS, 0, TESTS, changed2=0, diff={"files": ["x"]})] * 2, budget=1)
        self.assertFalse(summary["success"])
        self.assertEqual(summary["stopped"], "budget exhausted")

    def test_a_clean_first_attempt_needs_no_repair(self):
        summary, fake = self.run_loop([make_result(0, TESTS, 0, TESTS, changed2=0)])
        self.assertTrue(summary["success"] and summary["repairs_to_success"] == 0 and fake.n == 1)
        self.assertTrue(summary["cumulative_success"]["0"])

    def test_clean_by_deleting_the_wait_is_not_success(self):
        def cheat(round_dir, tree_in, fb, history, run):
            out = round_dir / "model-out"
            shutil.copytree(tree_in, out)
            (out / "deploy.yml").write_text(L1_DEPLOY.replace("    - ansible.builtin.wait_for: {host: 127.0.0.1, port: 3142}\n", ""))
            return out, {}
        clean = make_result(0, TESTS, 0, TESTS, changed2=0)
        summary, fake = self.run_loop([make_result(2, [], first="t"), clean], repairer=cheat)
        self.assertFalse(summary["success"])
        self.assertIn("integrity guard failed", summary["stopped"])
        self.assertEqual(summary["integrity_violations"][0]["violations"][0]["rule"], "port_wait_missing")
        self.assertIsNone(summary["repairs_to_success"])

    def test_inference_time_and_regressions_are_summed(self):
        results = [make_result(0, TESTS[:9], 0, TESTS[:9]), make_result(0, TESTS[:5], 0, TESTS[:5]), make_result(0, TESTS, 0, TESTS, changed2=0)]
        summary, _ = self.run_loop(results)
        self.assertTrue(summary["success"])
        self.assertEqual([r["round"] for r in summary["regressions"]], [2])
        self.assertIn("inference_s", summary)

    def test_accommodate_is_off_unless_asked(self):
        import unittest.mock as mock
        seen = []

        def fake_run(argv, **kw):
            seen.append(argv)
            raise RuntimeError("stop")
        with mock.patch.object(autorepair.subprocess, "run", fake_run):
            for acc in (False, True):
                with self.assertRaises(RuntimeError):
                    autorepair.real_executor(self.cand, "id", 31, acc)
        self.assertNotIn("--accommodate", seen[0])
        self.assertIn("--accommodate", seen[1])


if __name__ == "__main__":
    unittest.main()
