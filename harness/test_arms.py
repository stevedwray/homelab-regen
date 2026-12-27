"""The research checklist names topics, not answers."""
import re
import unittest
from pathlib import Path

ARMS = Path(__file__).resolve().parent / "arms"
FORBIDDEN = ["set_password", "add_user", "view_key", "assigned_by_roles", "certificatekeypairs", "service_account",
             "authorization_flow", "invalidation_flow", "bind_flow", "authentication_flow", "base_dn", "user_login",
             "/api", "api/v3", "v3", "core/", "instances", "POST ", "GET ", "PUT ", "PATCH ", "DELETE ", "slug", "pk"]


class Checklist(unittest.TestCase):
    def test_research_checklist_gives_no_endpoint_or_field_answers(self):
        text = (ARMS / "research.md").read_text()
        for word in FORBIDDEN:
            self.assertNotRegex(text, r"(?<![A-Za-z])" + re.escape(word) + r"(?![A-Za-z])", word)
        self.assertNotIn("/", text.replace("and/or", ""), "a path or a route")

    def test_research_instruction_starts_with_the_consult_instruction_unchanged(self):
        consult = (ARMS / "consult.md").read_text().strip()
        self.assertTrue((ARMS / "research.md").read_text().startswith(consult))

    def test_every_area_the_plan_names_is_there(self):
        text = (ARMS / "research.md").read_text().lower()
        for area in ("authentication and api access", "users and groups", "group membership and permissions",
                     "flows, stages and bindings", "ldap providers", "applications", "outposts and tokens",
                     "certificates and keypairs"):
            self.assertIn(area, text)


if __name__ == "__main__":
    unittest.main()


class Generated(unittest.TestCase):
    def test_arm_f_instruction_is_arm_d_unchanged_plus_one_paragraph_about_written_files(self):
        research = (ARMS / "research.md").read_text()
        text = (ARMS / "research-generated.md").read_text()
        self.assertTrue(text.startswith(research))
        extra = text[len(research):]
        self.assertIn("Files already written for you", extra)
        for word in FORBIDDEN:
            self.assertNotRegex(extra, r"(?<![A-Za-z])" + re.escape(word) + r"(?![A-Za-z])", word)


SIMPLICITY = """Prefer the simplest implementation that fully satisfies the specification. Use documented built-in capabilities of existing modules where available. Avoid redundant verification, unnecessary abstraction, speculative functionality and additional configuration that the specification does not require.

Preserve all required security controls, validation, error handling and idempotency. Verify unfamiliar return structures and configuration syntax against authoritative documentation. Do not assume the existence of undocumented fields or variables."""      # the operator's words, 27 December 2026


class Simplicity(unittest.TestCase):
    """Arm S differs from arm D by the operator's text and by nothing else."""

    def test_arm_s_instruction_is_arm_d_unchanged_plus_the_text_word_for_word(self):
        for level in (1, 2, 3):
            control = (ARMS / f"research-l{level}.md").read_text()
            self.assertEqual((ARMS / f"research-l{level}-simple.md").read_text(), f"{control}\n{SIMPLICITY}\n", level)
            self.assertNotIn("simplest", control)

    def run_sh(self, **env):
        """run.sh up to its first refusal, with a stub for everything it could reach: no server, model or library is touched."""
        import os, subprocess, tempfile
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "bin").mkdir()
            for name, body in (("python3", "exit 0"), ("pgrep", "exit 1"), ("curl", "exit 7"), ("sleep", "exit 0"), ("awk", "echo 0"), ("cat", "exit 0")):
                stub = Path(d) / "bin" / name
                stub.write_text(f"#!/bin/bash\n{body}\n")
                stub.chmod(0o755)
            subprocess.run(["bash", str(ARMS / "run.sh"), f"{d}/out"], env={**env, "PATH": f"{d}/bin:{os.environ['PATH']}", "HOME": d}, capture_output=True, timeout=30)
            return (Path(d) / "out/run.log").read_text()

    def test_run_sh_refuses_a_wrong_checklist_and_arm_s_without_its_file(self):
        checklist = lambda n: str(ARMS / f"research-l{n}.md")      # noqa: E731
        self.assertIn("needs CHECKLIST=arms/research-l2.md", self.run_sh(ARMS="D S", TASK="32", CHECKLIST=checklist(1)))
        self.assertIn("arm S needs a ladder task", self.run_sh(ARMS="D S"))
        self.assertIn("only 0 GiB free", self.run_sh(ARMS="D S", TASK="32", CHECKLIST=checklist(2)))      # every check before the model passed

    def test_the_arms_take_turns_at_going_first(self):
        text = (ARMS / "run.sh").read_text()
        self.assertIn("arm=${order[$(((i+rep-1)%n))]}", text)
        self.assertIn('S) options=(--vendor-docs $DOCS --instruction "${CHECKLIST%.md}-simple.md")', text)
        self.assertIn('D) options=(--vendor-docs $DOCS --instruction "$CHECKLIST")', text)


class ReturnedFields(unittest.TestCase):
    """Arm Q's checklist is arm D's with one item added at the end of the list, the same at every level."""
    ITEM = ('Results that a later task reads: the exact names and types of the fields the module or command returns, from the "Return values" part of its page, '
            'and how to write literal double braces in a playbook.')

    def test_one_line_is_added_and_it_names_no_answer(self):
        for level, number in ((1, 8), (2, 7), (3, 7)):
            control = (ARMS / f"research-l{level}.md").read_text().splitlines()
            changed = (ARMS / f"research-l{level}-fields.md").read_text().splitlines()
            at = changed.index(f"{number}. {self.ITEM}")
            self.assertTrue(changed[at - 1].startswith(f"{number - 1}. "))
            self.assertEqual(changed[:at] + changed[at + 1:], control, level)
        for word in ("Health", "State", "ID", "raw", "docker", "compose", "format"):
            self.assertNotRegex(self.ITEM, rf"(?i)\b{word}\b")

    def test_run_sh_gives_each_arm_its_checklist_and_pages(self):
        text = (ARMS / "run.sh").read_text()
        self.assertIn('R) options=(--vendor-docs $DOCS --instruction "$CHECKLIST" --vendor-pages "$PAGES")', text)
        self.assertIn('Q) options=(--vendor-docs $DOCS --instruction "${CHECKLIST%.md}-fields.md" --vendor-pages "$PAGES")', text)
        self.assertEqual(text.count("--vendor-pages"), 2)
        self.assertIn("arms R and Q need a ladder task", Simplicity.run_sh(self, ARMS="D R Q"))
        self.assertIn("only 0 GiB free", Simplicity.run_sh(self, ARMS="D R Q", TASK="32", CHECKLIST=str(ARMS / "research-l2.md")))


class LevelOneWording(unittest.TestCase):
    """The specification asks for the report page without the login, so nothing may say that the login protects it (configurations 1 to 4 did)."""

    def test_packet_and_checklists_agree_with_the_smoke_test(self):
        import sys
        sys.path.insert(0, str(ARMS.parent.parent))
        from ladder import build_packet
        texts = [build_packet.packet(31)] + [(ARMS / f"research-l1{s}.md").read_text() for s in ("", "-simple")]
        for text in texts:
            self.assertNotRegex(text, r"login for (its|the cache.{1,3}s) report")
            self.assertNotIn("report page and maintenance actions are protected", text)
        self.assertIn("require success; use no other variables", texts[0])


class Prefill(unittest.TestCase):
    """Generated files are placed, committed, listed in the packet, and any later change to them is reported."""

    def setUp(self):
        import shutil, subprocess, tempfile
        import run
        self.run, self.tmp = run, Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.ws, self.src = self.tmp / "ws", self.tmp / "gen"
        self.ws.mkdir()
        subprocess.run(["git", "-C", str(self.ws), "init", "-q"], check=True)
        (self.ws / "PACKET.md").write_text("packet\n")
        subprocess.run(["git", "-C", str(self.ws), "-c", "user.name=t", "-c", "user.email=t@t", "add", "."], check=True)
        subprocess.run(["git", "-C", str(self.ws), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "p"], check=True)
        (self.src / "terraform").mkdir(parents=True)
        (self.src / "terraform/stack.yaml").write_text("a: 1\n")
        (self.src / "network-rules.md").write_text("rules\n")
        (self.src / "NOT-GENERATED.md").write_text("# Left to a person or a model\n\n- 11 x playbook step\n")

    def test_placed_listed_and_changes_reported(self):
        manifest = self.run.add_prefill(self.ws, 9, self.src)
        out = self.ws / "output/task-09"
        self.assertEqual(sorted(manifest), ["network-rules.md", "terraform/stack.yaml"])
        self.assertFalse((out / "NOT-GENERATED.md").exists())
        packet = (self.ws / "PACKET.md").read_text()
        self.assertIn("Files already written for you", packet)
        self.assertIn("- terraform/stack.yaml", packet)
        self.assertIn("11 x playbook step", packet)
        self.assertEqual(self.run.prefill_report(out, manifest)["unchanged"], 2)
        (out / "terraform/stack.yaml").write_text("a: 2\n")
        (out / "network-rules.md").unlink()
        (out / "new.md").write_text("mine\n")
        report = self.run.prefill_report(out, manifest)
        self.assertEqual((report["modified"], report["deleted"], report["unchanged"]),
                         (["terraform/stack.yaml"], ["network-rules.md"], 0))
