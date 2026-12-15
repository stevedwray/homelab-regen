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
