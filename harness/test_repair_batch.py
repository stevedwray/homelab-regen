"""The batch driver and its report, against a fake guest and a fake model."""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "validation"))
import repair_batch  # noqa: E402
from test_autorepair import TESTS, Fake, L1_DEPLOY, make_result  # noqa: E402

CLEAN = make_result(0, TESTS, 0, TESTS, changed2=0)
BAD = make_result(2, [], first="t")


class Batch(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.manifest = []
        for name, task in (("L1-a", 31), ("L1-b", 31), ("L2-a", 32)):
            d = self.tmp / "drafts" / name
            d.mkdir(parents=True)
            (d / "deploy.yml").write_text(L1_DEPLOY if task == 31 else L1_DEPLOY.replace("3142", "3142"))
            self.manifest.append({"name": name, "task": task, "candidate": str(d)})

    def run_batch(self, scripts, budget=5, only=None):
        fakes = {k: Fake(self.tmp / k, v) for k, v in scripts.items()}
        for k in fakes:
            (self.tmp / k).mkdir(exist_ok=True)
        return repair_batch.run_batch(self.manifest, self.tmp / "out", budget, lambda i: fakes[i["name"]].executor, lambda i: fakes[i["name"]].repairer, only)

    def test_cumulative_success_counts_candidates_that_succeeded_with_at_most_n_repairs(self):
        rep = self.run_batch({"L1-a": [BAD, CLEAN], "L1-b": [BAD, BAD, BAD, CLEAN], "L2-a": [BAD] * 6})
        self.assertEqual(rep["cumulative_success"]["level 1"], {"0": 0, "1": 1, "2": 1, "3": 2, "4": 2, "5": 2})
        self.assertEqual(rep["cumulative_success"]["level 2"], {str(n): 0 for n in range(6)})
        self.assertEqual(rep["cumulative_success"]["all"], {"0": 0, "1": 1, "2": 1, "3": 2, "4": 2, "5": 2})
        self.assertEqual([c["additional_successes"] for c in rep["cost_by_repair"].values()], [1, 0, 1, 0, 0])
        self.assertEqual((rep["succeeded"], rep["failed"]), (["L1-a", "L1-b"], ["L2-a"]))
        self.assertEqual(rep["of"], {"all": 3, "level 1": 2, "level 2": 1})
        self.assertEqual(rep["per_candidate"]["L1-b"]["repairs_to_success"], 3)

    def test_cost_is_spread_over_the_successes_it_bought(self):
        c = repair_batch.cost_by_repair({"a": {"repair_seconds": [100], "repairs_to_success": 1}, "b": {"repair_seconds": [300, 50], "repairs_to_success": None}}, 2)
        self.assertEqual(c, {"1": {"inference_s": 400, "additional_successes": 1, "s_per_success": 400}, "2": {"inference_s": 50, "additional_successes": 0, "s_per_success": None}})

    def test_a_failure_in_the_infrastructure_stops_the_run_and_is_recorded(self):
        def broken(tree, rid):
            raise RuntimeError("the guest did not answer")
        rep = repair_batch.run_batch(self.manifest, self.tmp / "out", 5, lambda i: broken, lambda i: None)
        self.assertIn("L1-a: RuntimeError: the guest did not answer", rep["error"])
        self.assertEqual(rep["candidates"], 0)

    def test_only_runs_the_named_candidates_and_a_finished_candidate_is_not_redone(self):
        rep = self.run_batch({"L1-a": [BAD, CLEAN], "L1-b": [CLEAN], "L2-a": [CLEAN]}, only=["L1-a"])
        self.assertEqual(rep["candidates"], 1)
        again = self.run_batch({"L1-a": [], "L1-b": [CLEAN], "L2-a": [CLEAN]})          # L1-a has no scripted results left: it must resume
        self.assertEqual(again["candidates"], 3)
        self.assertEqual(again["per_candidate"]["L1-a"]["repairs_to_success"], 1)

    def test_the_report_is_written_and_names_the_columns_that_were_asked_for(self):
        self.run_batch({"L1-a": [BAD, CLEAN], "L1-b": [CLEAN], "L2-a": [BAD] * 6})
        text = (self.tmp / "out/report.md").read_text()
        for word in ("after 1", "after 2", "after 3", "after 5", "Regressions", "Inference s"):
            self.assertIn(word, text)
        self.assertTrue(json.loads((self.tmp / "out/report.json").read_text())["budget"] == 5)

    def test_rejudging_uses_the_current_guard_on_the_saved_trees_and_leaves_the_originals(self):
        rep = self.run_batch({"L1-a": [BAD, CLEAN], "L1-b": [CLEAN], "L2-a": [CLEAN]})
        # pretend a rule judged round 2 of L1-a differently when it ran
        f = self.tmp / "out/L1-a/round-02/round.json"
        r = json.loads(f.read_text())
        r["integrity"] = {"ok": False, "violations": [{"rule": "suppression_added", "detail": "x"}], "notes": []}
        r["success"] = False
        f.write_text(json.dumps(r))
        before = f.read_text()
        again = repair_batch.rejudge(self.manifest, self.tmp / "out")
        self.assertEqual(again["per_candidate"]["L1-a"]["repairs_to_success"], 1)
        self.assertEqual(again["integrity_changed_by_rejudging"], {"L1-a": [2]})
        self.assertEqual(f.read_text(), before)
        self.assertTrue((self.tmp / f"out/report-rejudged-guard{again['guard_version']}.md").is_file())


if __name__ == "__main__":
    unittest.main()
