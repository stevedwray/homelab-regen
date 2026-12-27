"""The stage runner: order, rule, refusals, and the repair transport when the Framework talks to itself. No model, guest or library is used."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import remote  # noqa: E402
import stage  # noqa: E402

PLAN = json.loads((HERE / "experiment-config/phase-e-stage1.json").read_text())


def rows(d, r, q):
    return [{"name": f"pe1-L2-{arm}-r{i}", "arm": arm, "level": 2, "clean": i <= n} for arm, n in (("D", d), ("R", r), ("Q", q)) for i in range(1, 13)]


class Runner(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.stage = stage.Stage(PLAN, self.tmp / "base", self.tmp / "runs")
        self.stage.base.mkdir()

    def draft(self, d, playbook=True):
        out = self.stage.folder(d) / "output-1"
        out.mkdir(parents=True)
        if playbook:
            (out / "deploy.yml").write_text("- hosts: all\n")

    def test_every_draft_runs_twice_and_each_arm_is_first_equally_often(self):
        order = self.stage.order()
        self.assertEqual(len(order), 72)
        self.assertEqual(set(Counter((d["arm"], d["r"]) for d, _ in order).values()), {2})
        self.assertEqual(Counter(d["arm"] for d, half in order[:36:3]), {"D": 4, "R": 4, "Q": 4})
        self.assertEqual([d["arm"] for d, _ in order[:3]], [d["arm"] for d, _ in order[36:39]][::-1])

    def test_the_rule_is_the_plan_s(self):
        for counts, candidate, on in (((3, 7, 8), "R", True), ((3, 7, 9), "Q", True), ((3, 6, 7), "R", False), ((3, 5, 7), "Q", True), ((3, 3, 6), "Q", False), ((4, 8, 6), "R", True)):
            got = stage.decide(rows(*counts), PLAN["rule"])
            self.assertEqual((got["candidate"], got["goes_on"]), (candidate, on), counts)

    def test_no_step_runs_before_the_one_it_needs(self):
        for step in ("score", "analyse", "repairs"):
            with self.assertRaisesRegex(stage.Stop, "needs"):
                getattr(self.stage, f"{step}_step")()

    def test_only_failed_drafts_with_a_playbook_are_repaired(self):
        for d in self.stage.drafts:
            self.draft(d, playbook=(d["arm"], d["r"]) != ("R", 12))
        names = [m["name"] for m in self.stage.manifest(rows(12, 10, 11))]
        self.assertEqual(sorted(names), ["pe1rep-L2-Q-r12", "pe1rep-L2-R-r11"])

    def test_scoring_stops_after_two_runs_without_a_result_and_logs_no_verdict(self):
        for d in self.stage.drafts:
            self.draft(d)
        self.stage.log("drafts complete")
        with mock.patch.object(stage.subprocess, "run", return_value=subprocess.CompletedProcess([], 0)) as run, self.assertRaisesRegex(stage.Stop, "two guest runs"):
            self.stage.score_step()
        self.assertEqual(sum("run_candidate.py" in str(c) for c in run.call_args_list), 2)

        def finish(argv, **_):
            if "--id" in argv:
                (out := self.stage.runs / argv[argv.index("--id") + 1]).mkdir(parents=True)
                (out / "result.json").write_text('{"clean": "secret verdict"}')
            return subprocess.CompletedProcess(argv, 0)
        with mock.patch.object(stage.subprocess, "run", side_effect=finish):
            self.stage.score_step()
        log = (self.stage.base / "stage.log").read_text()
        self.assertTrue(log.endswith("scoring complete\n"))
        self.assertNotIn("verdict", log)

    def test_an_unfinished_folder_is_kept(self):
        (self.tmp / "x").mkdir()
        (self.tmp / "x/f").write_text("1")
        self.stage.aside(self.tmp / "x")
        self.assertEqual([p.read_text() for p in self.tmp.glob("x.interrupted-*/f")], ["1"])

    def test_a_draft_spoiled_by_the_library_is_named(self):
        d = {"level": 2, "arm": "D", "r": 1}
        self.draft(d)
        folder = self.stage.folder(d)
        (folder / "result.json").write_text(json.dumps({"vendor_pages_sha": "x"}))
        (folder / "docs-calls.jsonl").write_text(json.dumps({"tool": "get_document", "failed": "timeout"}) + "\n" + json.dumps({"tool": "get_document", "not_corrected": ["vendor/a"]}) + "\n")
        self.assertEqual(len(self.stage.unusable(d)), 4)

    def test_the_blind_copy_shows_no_arm(self):
        d = {"level": 2, "arm": "Q", "r": 1}
        self.draft(d)
        (self.stage.folder(d) / "output-1/GAPS.md").write_text("Research 7")
        self.stage.blind([{**d, "name": "pe1-L2-Q-r1", "clean": False, "runs": [{"clean": False}]}])
        shown = [str(p.relative_to(self.stage.base / "blind")) for p in (self.stage.base / "blind").rglob("*")]
        self.assertIn("files/deploy.yml", " ".join(shown))
        self.assertNotRegex(" ".join(shown), "GAPS|-Q-")


class OnOneMachine(unittest.TestCase):
    def test_a_repair_round_goes_through_a_local_shell(self):
        """`bash -c` in the place of ssh: the same commands, with a stand-in for the model step."""
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        (tmp / "root/harness/arms").mkdir(parents=True)
        (tmp / "root/harness/repair_step.py").write_text(
            "import pathlib, shutil, sys\nr = pathlib.Path(sys.argv[sys.argv.index('--round') + 1])\nshutil.copytree(r / 'in/tree', r / 'out/tree')\n"
            "(r / 'out/tree/deploy.yml').write_text((r / 'in/FEEDBACK.md').read_text())\n(r / 'out/info.json').write_text('{\"requests\": 1}')\n")
        (tmp / "root/harness/arms/repair-session.sh").write_text(f"echo $1 >> '{tmp}/session'\n")
        (tmp / "cand").mkdir()
        (tmp / "cand/deploy.yml").write_text("old")
        (tmp / "results/x/round-01").mkdir(parents=True)
        with remote.RemoteSession(["bash", "-c"], root=str(tmp / "root")):
            tree, info = remote.make_remote_repairer(["bash", "-c"], str(tmp / "with space"), 32, "m", "p", root=str(tmp / "root"))(
                tmp / "results/x/round-01", tmp / "cand", "it's fixed", "", None)
        self.assertEqual(((tree / "deploy.yml").read_text(), info["requests"]), ("it's fixed", 1))
        self.assertEqual((tmp / "session").read_text().split(), ["start", "stop"])


if __name__ == "__main__":
    unittest.main()
