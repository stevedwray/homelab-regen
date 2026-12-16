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
