"""Paired repairs against a fake guest and a fake model: shared first run, order, resuming, the arm check, the rule. No GPU, guest or library."""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import capture  # noqa: E402
import paired  # noqa: E402
import remote  # noqa: E402
import select_pairs  # noqa: E402
from profiles import PROFILES  # noqa: E402
import autorepair  # noqa: E402
import standin  # noqa: E402
from tools import TOOLS  # noqa: E402
from test_autorepair import TESTS, L1_DEPLOY, make_result  # noqa: E402

PLAN = json.loads((HERE / "experiment-config/phase-d-pairs.json").read_text())
CLEAN, BAD = make_result(0, TESTS, 0, TESTS, changed2=0), make_result(2, [], first="t")
THOUGHT = 'event: content_block_delta\ndata: {"type":"content_block_delta","index":0,"delta":{"type":"thinking_delta","thinking":"hm"}}\n\n'


def write_capture(folder: Path, thinks: bool, status: int = 200):
    folder.mkdir(parents=True, exist_ok=True)
    c = capture.Capture(folder / capture.NAME)
    c.write("/v1/messages", {"messages": []}, status, (THOUGHT if thinks else "data: {}\n").encode(), None, 0.0)


class Pairs(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        pairs = []
        for n in "abc":
            tree = self.tmp / "drafts" / n
            tree.mkdir(parents=True)
            (tree / "deploy.yml").write_text(L1_DEPLOY)
            pairs.append({"name": n, "task": 31, "kind": "deployment", "block": 1, "candidate": str(tree), "sha256": paired.tree_sha(tree)})
        self.job = paired.Paired({**PLAN, "pairs": pairs}, 1, self.tmp / "base", self.tmp / "runs")
        self.job.base.mkdir()
        self.executed, self.repaired, self.wrong_arm = [], [], False
        self.results = {"c": {"start": CLEAN}}                      # a and b fail; c passes this time

    def guest(self, tree, rid, task, accommodate):
        self.assertFalse(accommodate)
        self.executed.append(rid)
        _, *arm, name, last = rid.split("-")
        result = self.results.get(name, {}).get("start", BAD) if last == "start" else (CLEAN if arm == ["think"] or last == "R03" else BAD)
        run = self.tmp / "runs" / rid
        run.mkdir(parents=True)
        (run / "result.json").write_text(json.dumps(result))
        return run

    def repairer(self, arm, task, sessions):
        def repair(round_dir, tree_in, fb, history, run):
            self.repaired.append((round_dir.parent.name, arm, round_dir.name, fb))
            out = round_dir / "remote-out"
            shutil.copytree(tree_in, out / "tree")
            info = {"exit": 0, "requests": 2, "prompt_tokens": 5, "completion_tokens": 100, "cap_hits": 0}
            (out / "info.json").write_text(json.dumps(info))
            write_capture(out, (arm == "think") != self.wrong_arm)
            return out / "tree", info
        return repair

    def go(self, *steps):
        with mock.patch.object(paired.autorepair, "real_executor", self.guest), mock.patch.object(self.job, "repairer", self.repairer), \
                mock.patch.object(self.job, "library", lambda: []), mock.patch.object(remote, "RemoteSession", mock.MagicMock()), \
                mock.patch.object(remote, "REMOTE_ROOT", str(paired.REPO)), mock.patch.object(paired.autorepair.feedback, "build", lambda run: f"feedback of {run.name}"):
            for step in steps:
                getattr(self.job, f"{step}_step")()

    def test_both_arms_start_from_one_execution_and_the_same_feedback(self):
        self.go("first", "repairs", "analyse")
        self.assertEqual([x for x in self.executed if x.endswith("start")], ["pd1-a-start", "pd1-b-start", "pd1-c-start"])
        self.assertFalse([x for x in self.executed if x.endswith("R01")])
        first = {(n, a): fb for n, a, r, fb in self.repaired if r == "round-01"}
        self.assertEqual(set(first), {(n, a) for n in "ab" for a in ("off", "think")})              # c passed: in neither arm
        self.assertEqual(first["a", "off"], first["a", "think"])
        self.assertEqual([(n, a) for n, a, r, _ in self.repaired if r == "round-01"], [("a", "off"), ("a", "think"), ("b", "think"), ("b", "off")])
        got = json.loads((self.job.base / "analysis-block-1.json").read_text())
        self.assertEqual(got["decision"]["after_one"], {"wins": 2, "losses": 0, "both": 0, "neither": 0})
        self.assertEqual(got["decision"]["after_two"], {"wins": 0, "losses": 0, "both": 2, "neither": 0})
        self.assertEqual([got["rows"][0][a]["completion_tokens"] for a in ("off", "think")], [200, 100])

    def test_every_candidate_of_every_round_is_kept(self):
        self.go("first", "repairs")
        for r in ("round-01/input", "round-01/output", "round-02/input", "round-02/output", "round-03/input", "start"):
            self.assertTrue((self.job.base / "repairs/off/a" / r / "deploy.yml").is_file(), r)

    def test_a_second_start_repeats_nothing_and_an_interrupted_round_is_made_again(self):
        self.go("first", "repairs")
        done = (len(self.executed), len(self.repaired))
        self.go("first", "repairs")
        self.assertEqual((len(self.executed), len(self.repaired)), done)
        base = self.job.base / "repairs/off/a"
        (base / "summary.json").unlink()
        (base / "round-03/round.json").unlink()
        self.go("repairs")
        self.assertEqual((len(self.executed), len(self.repaired)), (done[0] + 1, done[1]))
        self.assertEqual(len(list(base.glob("round-03.interrupted-*"))), 1)

    def test_an_arm_that_did_not_run_as_itself_stops_before_the_analysis(self):
        self.wrong_arm = True
        with self.assertRaisesRegex(paired.Stop, "no thinking in the thinking arm"):
            self.go("first", "repairs")
        with self.assertRaisesRegex(paired.Stop, "needs"):
            self.go("analyse")

    def test_a_changed_draft_is_refused(self):
        (self.tmp / "drafts/a/deploy.yml").write_text("- hosts: none\n")
        with self.assertRaisesRegex(paired.Stop, "not the one the plan names"):
            self.go("first")

    def test_refused_requests_are_a_fault(self):
        write_capture(self.tmp / "x", True, status=400)
        self.assertIn("1 requests refused or failed (400)", paired.session_faults(self.tmp / "x", True))


class Rule(unittest.TestCase):
    def test_the_rule_of_the_plan(self):
        rows = lambda w, l, n: [{a: {"clean1": False, "clean2": (a == "think") if i < w else (a == "off") if i < w + l else True} for a in ("off", "think")} for i in range(n)]
        for w, l, n, block, follows in ((5, 0, 16, 1, "confirm"), (4, 0, 16, 1, "next block"), (3, 3, 16, 1, "next block"), (1, 2, 16, 1, "stop"), (6, 2, 32, 2, "confirm"), (5, 2, 32, 2, "stop")):
            self.assertEqual(paired.decide(rows(w, l, n), PLAN["rule"], block, ["off", "think"])["follows"], follows, (w, l, block))


class Plan(unittest.TestCase):
    def test_the_arms_differ_only_in_the_publisher_s_settings(self):
        off, think = (PROFILES[PLAN["arms"][a]] for a in ("off", "think"))
        self.assertEqual({k for k in off | think if off.get(k) != think.get(k)}, {"temperature", "top_p", "presence_penalty", "thinking"})
        self.assertEqual((think["temperature"], think["top_p"], think["presence_penalty"], think["top_k"]), (1.0, 0.95, 0.0, 20))

    def test_the_pilot_uses_no_draft_of_the_comparison(self):
        self.assertFalse({p["sha256"] for p in PLAN["pairs"]} & {p["sha256"] for p in PLAN["pilot"]["repairs"]})
        self.assertEqual(len({p["sha256"] for p in PLAN["pairs"]}), 26)

    def test_the_draw_is_repeatable_and_blind_to_later_repairs(self):
        drafts = [{"name": f"L2-{k[0]}-{i}", "task": 32, "kind": k} for k, n in (("own check", 18), ("deployment", 4), ("behaviour", 1)) for i in range(n)] + [{"name": f"L3-{i}", "task": 33, "kind": "behaviour"} for i in range(6)]
        pairs, left = select_pairs.choose(drafts)
        self.assertEqual((pairs, left), select_pairs.choose(drafts))
        self.assertEqual([sum(p["block"] == b for p in pairs) for b in (1, 2)], [16, 10])
        self.assertEqual(len(left), 3)


@unittest.skipUnless(shutil.which("bwrap") and TOOLS["claude"].binary.is_file(), "bwrap or claude not installed")
class RealSession(unittest.TestCase):
    """Claude Code itself in the sandbox, against a stand-in model that thinks when a request asks for it."""

    def session(self, arm):
        server = standin.start()
        server.thinks = True
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        (tmp / "tree").mkdir()
        (tmp / "tree/deploy.yml").write_text("- hosts: all\n")
        repairer = autorepair.make_model_repairer("standin", f"http://127.0.0.1:{server.server_port}", "none", PROFILES[PLAN["arms"][arm]], 180, "http://127.0.0.1:1/mcp", None, 32)
        repairer(tmp, tmp / "tree", "feedback", "history", None)
        return [r for r in server.seen if r.get("tools")], tmp / "session"

    def test_the_thinking_arm_asks_for_thinking_and_gets_it_handed_back(self):
        sent, folder = self.session("think")
        for r in sent:
            self.assertEqual((r["thinking"], r["temperature"], r["top_p"], r["top_k"], r["presence_penalty"], r["max_tokens"]), ({"type": "enabled"}, 1.0, 0.95, 20, 0.0, 32768))
            self.assertNotIn("output_config", r)
        self.assertIn("marker-thought", json.dumps(sent[-1]["messages"]))
        self.assertEqual(paired.session_faults(folder, True), [])
        self.assertGreater(capture.thinking(capture.read(folder / capture.NAME))["handed_back"], 0)

    def test_the_baseline_sends_what_it_always_sent(self):
        sent, folder = self.session("off")
        for r in sent:
            self.assertEqual((r["temperature"], r["top_p"], r["top_k"], r["max_tokens"]), (0.7, 0.8, 20, 32768))
            self.assertFalse({"thinking", "output_config", "presence_penalty", "reasoning_effort"} & set(r))
        self.assertEqual(paired.session_faults(folder, False), [])


if __name__ == "__main__":
    unittest.main()
