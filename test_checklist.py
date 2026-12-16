"""A derived checklist names topics and gives no answer: no route, method or field."""
import re
import unittest
from pathlib import Path

import apidocs
import checklist

SCHEMA = Path.home() / "homelab-model-tests/vendor-docs/authentik-2026.8.5/schema.yml"
ANSWERS = ["set_password", "add_user", "view_key", "assigned_by_roles", "certificatekeypairs", "authorization_flow",
           "invalidation_flow", "bind_flow", "api/v3", "/settings/set", "/api/", "slug", "POST ", "PATCH ", "PUT ", "DELETE "]


class Derived(unittest.TestCase):
    def test_no_answers_for_any_task_with_a_service(self):
        for task in (1, 2, 3, 5, 8, 9, 10, 12):
            text, _ = checklist.build(task)
            for word in ANSWERS:
                self.assertNotIn(word, text, (task, word))
            self.assertNotIn("/", text.replace("and/or", ""), f"task {task} has a path or route")

    def test_task_9_names_the_areas_its_steps_ask_for(self):
        if not SCHEMA.is_file():
            self.skipTest("schema not on this machine")
        text, used = checklist.build(9, apidocs.load(SCHEMA))
        for area in ("user", "group", "LDAP provider", "application", "flow", "outpost", "role"):
            self.assertRegex(text, rf"\b{area}\b")
        self.assertGreater(used["technologies"], 3)

    def test_a_task_without_a_service_says_so(self):
        text, used = checklist.build(13)
        self.assertEqual(text, "")
        self.assertIn("no service", used)


if __name__ == "__main__":
    unittest.main()
