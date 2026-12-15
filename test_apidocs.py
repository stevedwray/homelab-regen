"""Tests of apidocs.py against a made-up schema and playbook."""
import tempfile
import unittest
from pathlib import Path

import apidocs

SCHEMA = {"paths": {"/things/": {"post": {"requestBody": {"content": {"application/json": {"schema": {"$ref": "#/components/schemas/Thing"}}}}},
                                 "get": {"parameters": [{"in": "query", "name": "name"}]}},
                    "/things/{id}/start/": {"post": {}}},
          "components": {"schemas": {"Thing": {"type": "object", "required": ["name", "slug"],
                                               "properties": {"name": {"type": "string"}, "slug": {"type": "string"}}}}}}

PLAY = """- hosts: all
  vars:
    api: "https://{{ host }}/api/v3"
  tasks:
    - ansible.builtin.uri: {url: "{{ api }}/things/?name=a"}
    - ansible.builtin.uri: {url: "{{ api }}/things/{{ pk }}/start/", method: POST}
    - ansible.builtin.uri: {url: "{{ api }}/things/", method: POST, body_format: json, body: {name: a, colour: red}}
    - ansible.builtin.uri: {url: "{{ api }}/widgets/", method: POST}
    - ansible.builtin.shell: curl -X DELETE https://h/api/v3/things/
"""


class Calls(unittest.TestCase):
    def test_wrong_calls_are_named_and_right_ones_are_not(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "deploy.yml").write_text(PLAY)
            found, read = apidocs.check(SCHEMA, Path(tmp))
        self.assertEqual(read, 5)
        self.assertEqual([line.rsplit(" (", 1)[0] for line in found], [
            "POST /api/v3/things/: fields it does not have: colour; required fields not sent: slug",
            "POST /api/v3/widgets/: no such path",
            "DELETE /api/v3/things/: path exists, but does not accept DELETE"])

    def test_a_draft_that_leaves_work_out_scores_lower_not_higher(self):
        operations = [{"name": "start", "calls": ["POST /things/{}/start/"], "attempt": "start"},
                      {"name": "create", "calls": ["POST /things/"], "attempt": "things"},
                      {"name": "link", "calls": ["POST /things/ name"], "attempt": "things"},
                      {"name": "delete", "calls": ["DELETE /gone/"], "attempt": "gone"}]
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "deploy.yml").write_text(PLAY)
            (Path(tmp) / "more.py").write_text("post('/api/v3/things/')")
            got = apidocs.score(SCHEMA, operations, Path(tmp))
        self.assertEqual((got["correct"], got["attempted_wrongly"], got["omitted"]),
                         (["start"], ["create", "link"], ["delete"]))
        self.assertEqual((got["wrong_calls"], got["no_such_path"], got["wrong_method"]), (3, 1, 1))
        self.assertEqual(got["scripts_not_read"], ["more.py"])

    def test_the_extract_names_required_fields(self):
        self.assertIn("    slug (required): string", apidocs.extract(SCHEMA, ["/things/"]))


if __name__ == "__main__":
    unittest.main()
