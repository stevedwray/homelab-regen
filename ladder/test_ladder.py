"""Tests of the ladder machinery that need no guest: packets, static check, controls, synthetic environment, feedback, outcome."""
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "validation"))
sys.path.insert(0, str(ROOT / "harness"))

from ladder import build_packet, controls, guest_level, static, synthetic  # noqa: E402
from ladder.levels import LEVELS  # noqa: E402
import autorepair  # noqa: E402
import feedback  # noqa: E402


class Packets(unittest.TestCase):
    def test_each_packet_holds_its_own_level_only(self):
        p31, p32 = build_packet.packet(31), build_packet.packet(32)
        self.assertIn("ladder_cache", p31)
        self.assertNotIn("ladder_data", p31)
        self.assertIn("ladder_data", p32)
        self.assertNotIn("ladder_cache", p32)
        p33 = build_packet.packet(33)
        self.assertIn("ladder_proxy", p33)
        self.assertNotIn("ladder_cache", p33)
        self.assertNotIn("ladder_data", p33)
        self.assertNotIn("ladder_proxy", p31 + p32)

    def test_packets_hold_no_test_or_reference_material(self):
        for task in LEVELS:
            p = build_packet.packet(task)
            for word in ("accept_l1", "accept_l2", "accept_l3", "guest_l3", "clean-l3", "ladder.test", "reference", "seeded", "baseline-ports", "doCount", "clean-l1", "calibration", "PATCHES"):
                self.assertNotIn(word, p, f"task {task}: {word}")

    def test_every_secret_is_in_the_environment_table(self):
        for task, level in LEVELS.items():
            p = build_packet.packet(task)
            for name, kind, _ in build_packet.environment(level["service"]):
                self.assertIn(name, p)

    def test_packet_py_serves_them(self):
        import packet
        self.assertEqual(packet.packet(31), build_packet.packet(31))

    def test_task_numbers_do_not_clash_with_the_lab_tasks(self):
        from speclib import TASKS
        self.assertFalse(set(LEVELS) & set(TASKS))


class Static(unittest.TestCase):
    def check(self, folder, task):
        return static.findings(Path(folder), task)

    def test_references_pass(self):
        for task, d in ((31, "l1"), (32, "l2"), (33, "l3")):
            fails, _ = self.check(HERE / "reference" / d, task)
            self.assertEqual(fails, [], d)

    def test_controls_are_static_clean_apart_from_what_they_seed(self):
        with tempfile.TemporaryDirectory() as tmp:
            for level, task in ((1, 31), (2, 32), (3, 33)):
                for c in controls.CONTROLS[level]:
                    out = controls.build(level, c["name"], Path(tmp) / f"{level}-{c['name']}")
                    fails, _ = self.check(out, task)
                    self.assertEqual(fails, [], c["name"])     # a static check cannot see these: that is why there are behavioural tests

    def test_findings(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "deploy.yml").write_text("- hosts: all\n  tasks:\n    - name: x\n      ansible.builtin.copy:\n        dest: /x\n        content: \"{{ lookup('env', 'APT_CACHER_2_ADMIN_PASSWORD') }} {{ lookup('env', 'INVENTED') }}\"\n"
                                          "    - name: y\n      ansible.builtin.command: ping 10.1.2.3\n")
            (d / "ansible.cfg").write_text("[defaults]\n")
            fails, notes = self.check(d, 31)
            text = " | ".join(fails)
            for want in ("INVENTED", "no no_log", "literal address", "ansible.cfg"):
                self.assertIn(want, text)

    def test_missing_playbook_and_bad_yaml(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(self.check(tmp, 31)[0], ["no deploy.yml in the output"])
            (Path(tmp) / "deploy.yml").write_text("- hosts: [\n")
            self.assertIn("does not parse", self.check(tmp, 31)[0][0])

    def test_pull_is_noted(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "deploy.yml").write_text("- hosts: all\n  tasks:\n    - community.docker.docker_compose_v2:\n        project_src: /x\n        pull: always\n")
            self.assertTrue(any("pulls images" in n for n in self.check(tmp, 32)[1]))


class Controls(unittest.TestCase):
    def test_every_control_applies_exactly_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            for level in (1, 2, 3):
                for c in controls.CONTROLS[level]:
                    controls.build(level, c["name"], Path(tmp) / f"{level}{c['name']}")

    def test_every_failing_test_a_control_names_exists(self):
        from ladder import accept_l1, accept_l2, accept_l3
        known = {1: {t.__name__[2:] for t in accept_l1.TESTS} | {"rotation"}, 2: {t.__name__[2:] for t in accept_l2.TESTS} | {"persistence"}, 3: {t.__name__[2:] for t in accept_l3.TESTS} | set(accept_l3.STAGED)}
        for level in (1, 2, 3):
            for c in controls.CONTROLS[level]:
                self.assertTrue(set(c["fails"]) <= known[level], c["name"])

    def test_every_test_has_a_control_that_fails_it(self):
        from ladder import accept_l1, accept_l2, accept_l3
        names = {1: {t.__name__[2:] for t in accept_l1.TESTS} | {"rotation"}, 2: {t.__name__[2:] for t in accept_l2.TESTS} | {"persistence"}, 3: {t.__name__[2:] for t in accept_l3.TESTS} | set(accept_l3.STAGED)}
        for level in (1, 2, 3):
            covered = {n for c in controls.CONTROLS[level] for n in c["fails"]}
            exempt = {1: {"package", "report"}, 2: set(), 3: set()}[level]   # a package that is not installed cannot be a defect of a working playbook; the service tests cover a stopped service
            self.assertEqual(names[level] - covered - exempt - ({"no_extras"} if level == 1 else set()), set(), f"level {level}: tests no control fails")


class Environment(unittest.TestCase):
    def test_synthetic_values_are_random_and_files_are_private(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp) / "a", Path(tmp) / "b"
            synthetic.build("ladder_cache", a)
            synthetic.build("ladder_cache", b)
            self.assertNotEqual((a / "admin_password.secret").read_text(), (b / "admin_password.secret").read_text())
            self.assertEqual(oct((a / "env.sh").stat().st_mode & 0o777), "0o600")
            self.assertIn("LAB_IP_EGRESS_2", (a / "env.sh").read_text())
            self.assertIn((a / "admin_password.secret").read_text(), (a / "env.sh").read_text())


def result(level, **parts):
    base = {"level": level, "evaluator_version": 1,
            "pass1": {"rc": 0, "recap": [{"host": "target", "ok": 5, "changed": 4, "unreachable": 0, "failed": 0}]},
            "pass2": {"rc": 0, "recap": [{"host": "target", "ok": 5, "changed": 0, "unreachable": 0, "failed": 0}]},
            "state_difference": {}}
    base.update(parts)
    return base


good = lambda *names: {n: {"result": "pass", "evidence": "x"} for n in names}


class Outcome(unittest.TestCase):
    def test_level_1_needs_the_password_change_stage(self):
        r = result(1, acceptance1=good("a"), acceptance2=good("a"))
        self.assertFalse(autorepair.outcome(r)["functional"])
        r["acceptance3"] = good("a", "rotation")
        self.assertTrue(autorepair.outcome(r)["functional"])
        r["acceptance3"]["rotation"]["result"] = "fail"
        self.assertFalse(autorepair.outcome(r)["functional"])

    def test_level_2_needs_the_persistence_stage(self):
        r = result(2, acceptance1=good("a"), acceptance2=good("a"))
        self.assertFalse(autorepair.outcome(r)["functional"])
        r["acceptance_final"] = good("persistence")
        self.assertTrue(autorepair.outcome(r)["functional"])

    def test_the_lab_task_is_unchanged(self):
        r = result(None, acceptance1=good("a"), acceptance2=good("a"))
        r.pop("level")
        self.assertTrue(autorepair.outcome(r)["functional"])

    def test_state_and_operational_idempotence_are_separate(self):
        r = result(2, acceptance1=good("a"), acceptance2=good("a"), acceptance_final=good("p"))
        r["state_difference"] = {"containers": {"after_first": ["a"], "after_second": ["b"]}}
        o = autorepair.outcome(r)
        self.assertTrue(o["functional"] and not o["state_idempotent"] and o["operational_idempotent"])


class Level3Outcome(unittest.TestCase):
    def full(self):
        repeat = {"rc": 0, "recap": [{"changed": 0}]}
        return result(3, acceptance1=good("a"), acceptance2=good("a"), acceptance_restart=good("restart_persistence"), acceptance3=good("a", "replacement"),
                      pass3={"rc": 0, "recap": [{"changed": 3}]}, pass4=repeat, state_difference4={})

    def test_clean_needs_every_stage_and_a_quiet_fourth_deployment(self):
        from ladder import gates
        self.assertTrue(autorepair.outcome(self.full())["clean"])
        self.assertTrue(gates.judge_reference(self.full(), 3)["holds"])
        for change in (lambda r: r.pop("acceptance_restart"), lambda r: r.pop("acceptance3"), lambda r: r.pop("pass4"), lambda r: r["pass4"]["recap"][0].update(changed=1),
                       lambda r: r.update(state_difference4={"files": ["/x"]}), lambda r: r["acceptance3"]["replacement"].update(result="fail")):
            r = self.full()
            change(r)
            self.assertFalse(autorepair.outcome(r)["clean"])
            self.assertFalse(gates.judge_reference(r, 3)["holds"])

    def test_feedback_names_level_3_stages(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / "logs").mkdir()
            r = self.full()
            r["acceptance3"]["replacement"] = {"result": "fail", "evidence": "the new certificate is served: False"}
            r["state_difference4"] = {"files": ["/x"]}
            (run / "result.json").write_text(json.dumps(r))
            text = feedback.build(run)
        for want in ("Deployment 3 (the certificate and key files were replaced)", "after the container runtime was restarted", "the new certificate is served and no copy", "between deployments 3 and 4"):
            self.assertIn(want, text)
        self.assertNotIn("admin password", text)

    def refused(self, level: dict) -> str:
        """run_candidate.py's refusal for a level 3 run, in this process, with every connection to the validation host made an error: a test must never reach a guest."""
        from unittest import mock
        sys.path.insert(0, str(ROOT / "validation"))
        import run_candidate
        argv = ["run_candidate.py", "--approved", "--task", "33", "--tree", str(HERE / "reference/l3"), "--id", "x"]
        with mock.patch.dict(run_candidate.LEVELS, {33: {**run_candidate.LEVELS[33], **level}}), mock.patch.object(run_candidate, "refuse_production"), \
                mock.patch.object(run_candidate, "ssh", side_effect=AssertionError("connected to the validation host")), mock.patch.object(sys, "argv", argv), \
                self.assertRaises(SystemExit) as stop:
            run_candidate.main()
        return str(stop.exception)

    def test_a_level_without_a_guest_is_refused(self):
        self.assertIn("no validation guest yet", self.refused({"ct": None}))

    def test_a_guest_in_use_is_not_restored_under_the_other_run(self):
        sys.path.insert(0, str(ROOT / "validation"))
        import run_candidate
        held = run_candidate.lock_guest(999999)
        try:
            self.assertIn("in use by another run", self.refused({"ct": 999999}))
        finally:
            held.close()


class Feedback(unittest.TestCase):
    def test_level_feedback_uses_level_wording_and_labels(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / "logs").mkdir()
            r = result(2, acceptance1={"db_login": {"result": "fail", "evidence": "rc 2: psql: error"}}, acceptance2=good("db_login"),
                       acceptance_final={"persistence": {"result": "fail", "evidence": "database row after recreate: False"}})
            (run / "result.json").write_text(json.dumps(r))
            text = feedback.build(run)
            self.assertIn("can sign in to the database authentik over the network", text)
            self.assertIn("after the stack was taken down and brought up again", text)
            self.assertNotIn("ldapservice", text)
            for word in ("accept_l2", "t_persistence", "evaluator", "ladder-sentinel"):
                self.assertNotIn(word, text)

    def test_the_lab_feedback_is_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            (run / "logs").mkdir()
            r = result(None, acceptance1={"users": {"result": "fail", "evidence": {"found": 1}}}, acceptance2=good("users"))
            r.pop("level")
            (run / "result.json").write_text(json.dumps(r))
            text = feedback.build(run)
            self.assertIn("Acceptance requirements after deployment 1", text)
            self.assertIn("ldapservice user exist", text)

    def test_every_test_has_a_requirement_sentence(self):
        from ladder import accept_l1, accept_l2, accept_l3
        from ladder.requirements import BY_LEVEL
        for level, mod in ((1, accept_l1), (2, accept_l2), (3, accept_l3)):
            for t in mod.TESTS:
                self.assertIn(t.__name__[2:], BY_LEVEL[level])


class Isolation(unittest.TestCase):
    def test_ladder_material_is_forbidden_in_a_model_workspace(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            (ws / "ladder/reference").mkdir(parents=True)
            (ws / "accept_l1.py").write_text("x")
            found = autorepair.check_isolation(ws)
            self.assertIn("ladder", " ".join(found))
            self.assertIn("accept_l1.py", found)


class GuestDiff(unittest.TestCase):
    def test_diff_names_what_changed(self):
        a = {"files": {"/x": "1", "/y": "1"}, "service": {"InvocationID": "a"}}
        b = {"files": {"/x": "1", "/y": "2"}, "service": {"InvocationID": "b"}}
        d = guest_level.diff(a, b)
        self.assertEqual(d["files"], ["/y"])
        self.assertIn("service", d)
        self.assertEqual(guest_level.diff(a, a), {})


if __name__ == "__main__":
    unittest.main()


class Gates(unittest.TestCase):
    def test_reference_must_pass_everything_and_repeat_cleanly(self):
        from ladder import gates
        ok = result(2, acceptance1=good("a"), acceptance2=good("a"), acceptance_final=good("persistence"))
        self.assertTrue(gates.judge_reference(ok, 2)["holds"])
        bad = result(2, acceptance1=good("a"), acceptance2=good("a"), acceptance_final={"persistence": {"result": "fail", "evidence": ""}})
        self.assertFalse(gates.judge_reference(bad, 2)["holds"])
        noisy = result(2, acceptance1=good("a"), acceptance2=good("a"), acceptance_final=good("persistence"))
        noisy["pass2"]["recap"][0]["changed"] = 1
        self.assertFalse(gates.judge_reference(noisy, 2)["holds"])
        missing = result(1, acceptance1=good("a"), acceptance2=good("a"))
        self.assertFalse(gates.judge_reference(missing, 1)["holds"])    # level 1 has no password-change stage recorded

    def test_a_control_must_fail_the_tests_it_names(self):
        from ladder import gates
        control = {"name": "x", "fails": ["db_login"]}
        caught = result(2, acceptance1={"db_login": {"result": "fail", "evidence": ""}}, acceptance2=good("db_login"))
        self.assertTrue(gates.judge_control(caught, control)["holds"])
        missed = result(2, acceptance1=good("db_login"), acceptance2=good("db_login"))
        self.assertFalse(gates.judge_control(missed, control)["holds"])

    def test_a_repeat_defect_control_must_show_a_repeat_difference(self):
        from ladder import gates
        control = {"name": "r", "fails": [], "also_not_idempotent": True}
        quiet = result(2, acceptance1=good("a"), acceptance2=good("a"))
        self.assertFalse(gates.judge_control(quiet, control)["holds"])
        loud = result(2, acceptance1=good("a"), acceptance2=good("a"))
        loud["state_difference"] = {"containers": {}}
        self.assertTrue(gates.judge_control(loud, control)["holds"])

    def test_running_needs_approval(self):
        import subprocess
        r = subprocess.run([sys.executable, "-m", "ladder.gates", "run", "1"], cwd=ROOT, capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("--approved", r.stderr)


class GatesUnrelated(unittest.TestCase):
    def test_an_unrelated_failure_means_the_control_does_not_hold(self):
        from ladder import gates
        control = {"name": "x", "fails": ["volumes"]}
        r = result(2, acceptance1={"volumes": {"result": "fail", "evidence": ""}, "db_login": {"result": "fail", "evidence": ""}}, acceptance2=good("volumes"))
        j = gates.judge_control(r, control)
        self.assertEqual(j["unrelated_failures"], ["db_login"])
        self.assertFalse(j["holds"])
        control["consequential"] = ["db_login"]
        self.assertTrue(gates.judge_control(r, control)["holds"])


class DocsPrep(unittest.TestCase):
    def test_html_becomes_markdown(self):
        from ladder import docs_prep
        md = docs_prep.html_to_md("<html><head><title>x</title></head><body><h2>Setup</h2><p>Set <code>Proxy</code> now.</p><pre>Proxy: http://a:3128</pre><ul><li>one</li></ul></body></html>")
        self.assertIn("## Setup", md)
        self.assertIn("`Proxy`", md)
        self.assertIn("```\nProxy: http://a:3128\n```", md)
        self.assertIn("- one", md)
        self.assertNotIn("<", md)

    def test_module_page_keeps_parameters_defaults_and_examples(self):
        from ladder import docs_prep
        doc = {"doc": {"short_description": "Manage lines", "description": ["Use O(line) with V(present)."], "collection": "ansible.builtin",
                       "options": {"state": {"type": "str", "default": "present", "choices": ["absent", "present"], "description": ["Whether the line is there."]}}},
               "examples": "- ansible.builtin.lineinfile:\n    path: /x", "return": {}}
        page = docs_prep.module_page("ansible.builtin.lineinfile", doc, "test")
        for want in ("# ansible.builtin.lineinfile", "### `state`", "default `present`", "`absent`", "`line`", "```yaml"):
            self.assertIn(want, page)
