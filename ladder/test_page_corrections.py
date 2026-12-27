"""The corrected return values hold every field of ansible-doc's output, and the check that says so notices a missing or wrong one."""
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
from ladder import docs_prep, page_corrections  # noqa: E402

RETURN = {"containers": {"type": "list", "elements": "dict", "returned": "success", "description": ["The containers."], "contains": {
    "State": {"type": "str", "description": ["The state."], "sample": "running"},
    "Ports": {"type": "list", "elements": "dict", "description": ["Ports.", "More."], "contains": {"Protocol": {"type": "str", "choices": ["tcp", "udp"], "description": "It"}}}}},
    "status": {"type": "dict", "returned": "when O(state=started)", "description": "A dict", "sample": {"a": ["`x`", 1]}}}
DOC = {"doc": {"short_description": "s", "description": "d"}, "examples": "- name: x", "return": RETURN}


class Writer(unittest.TestCase):
    def setUp(self):
        self.section = page_corrections.split(docs_prep.module_page("a.b.c", DOC, "src"))[1]

    def test_nested_fields_types_samples_and_choices_are_written(self):
        self.assertIn("- `containers` (list of dict; returned success): The containers. Each item has these fields:\n", self.section)
        self.assertIn("\n  - `State` (str): The state. Sample: `running`\n", self.section)
        self.assertIn("\n    - `Protocol` (str): It. One of `tcp`, `udp`.\n", self.section)
        self.assertIn('(dict; returned when `state=started`): A dict. Sample: `` {"a": ["`x`", 1]} ``', self.section)

    def test_the_check_passes_and_notices_each_kind_of_error(self):
        self.assertEqual(page_corrections.problems(RETURN, self.section), [])
        for was, now in (("  - `State` (str): The state. Sample: `running`\n", ""), ("`State` (str)", "`State` (dict)"), ("`running`", "`stopped`"),
                         ("`State`", "`Status`"), ("    - `Protocol`", "  - `Protocol`")):
            self.assertTrue(page_corrections.problems(RETURN, self.section.replace(was, now)), was)

    def test_a_page_that_differs_elsewhere_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "a.b.c.md").write_text(docs_prep.module_page("a.b.c", DOC, "ansible-doc -j on the validation guest").replace("- name: x", "- name: y"))
            self.assertTrue(page_corrections.corrections({"a.b.c": DOC}, Path(d))[1])


class Recorded(unittest.TestCase):
    def test_the_recorded_pages_name_the_compose_fields_the_drafts_guessed(self):
        pages = json.loads((REPO / "harness/arms/corrected-pages.json").read_text())
        self.assertEqual(len(pages), 20)
        page = pages["vendor/ansible-community-docker/90-ansible-doc-cli/modules/community.docker.docker_compose_v2.md"]
        for field in ("Health", "ID"):
            self.assertNotRegex(page["before"], rf"`{field}`")
            self.assertRegex(page["after"], re.compile(rf"^  - `{field}` ", re.M))


if __name__ == "__main__":
    unittest.main()
