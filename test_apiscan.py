import tempfile
import unittest
from pathlib import Path

import apiscan

SCHEMA = {"paths": {
    "/core/users/": {"post": {"requestBody": {"content": {"application/json": {"schema": {
        "type": "object", "required": ["username"], "properties": {"username": {}, "name": {}}}}}}}, "get": {}},
    "/core/users/{id}/set_password/": {"post": {"requestBody": {"content": {"application/json": {"schema": {
        "type": "object", "required": ["password"], "properties": {"password": {}}}}}}}},
    "/core/groups/": {"post": {"requestBody": {"content": {"application/json": {"schema": {
        "type": "object", "required": ["name"], "properties": {"name": {}, "users": {}}}}}}}},
    "/flows/instances/": {"post": {"requestBody": {"content": {"application/json": {"schema": {
        "type": "object", "required": ["name", "slug"], "properties": {"name": {}, "slug": {}}}}}}}},
}}
OPERATIONS = [
    {"name": "create user", "calls": ["POST /core/users/"], "attempt": "users"},
    {"name": "set password", "calls": ["POST /core/users/{}/set_password/"], "attempt": "set_password"},
    {"name": "create group", "calls": ["POST /core/groups/"], "attempt": "groups"},
    {"name": "create flow", "calls": ["POST /flows/instances/"], "attempt": "flows"},
    {"name": "something else", "calls": ["POST /core/tokens/"], "attempt": "tokens"},
]


def draft(text: str, name="play.yml") -> Path:
    folder = Path(tempfile.mkdtemp())
    (folder / name).write_text(text)
    return folder


class Reading(unittest.TestCase):
    def test_script_in_a_playbook_is_read(self):
        out = draft('''- hosts: all
  tasks:
    - ansible.builtin.shell: |
        curl -s -X POST "${API}/api/v3/core/users/" -d '{}'
        curl -s -H "x: y" \\
          -X POST "${API}/api/v3/core/users/${UID}/set_password/"
''')
        got = apiscan.score(SCHEMA, OPERATIONS, out)
        self.assertEqual(got["correct"], ["create user", "set password"])

    def test_helper_named_for_its_method(self):
        out = draft('''- hosts: all
  vars: {service: authentik}
  tasks:
    - ansible.builtin.copy:
        content: |
          post "/core/groups/" "$body"
          post "/core/groups/{}/users/" "$body"
        dest: /x.sh
''')
        got = apiscan.score(SCHEMA, OPERATIONS, out)
        self.assertEqual(got["correct"], ["create group"])
        self.assertEqual(got["wrong_calls"], 1)

    def test_wrong_method_and_missing_field_are_incorrect(self):
        out = draft('''- hosts: all
  tasks:
    - ansible.builtin.uri:
        url: https://x/api/v3/flows/instances/
        method: POST
        body: {name: a}
''')
        got = apiscan.score(SCHEMA, OPERATIONS, out)
        self.assertEqual(got["incorrect"], ["create flow"])
        self.assertEqual(got["omitted"], ["create user", "set password", "create group", "something else"])

    def test_a_call_whose_method_cannot_be_found_is_unevaluable(self):
        out = draft('''- hosts: all
  vars: {service: authentik}
  tasks:
    - ansible.builtin.copy:
        content: |
          do_call "$BASE/core/groups/"
        dest: /x.sh
''')
        got = apiscan.score(SCHEMA, OPERATIONS, out)
        self.assertEqual(got["unevaluable"], ["create group"])
        self.assertNotIn("create group", got["omitted"] + got["incorrect"])

    def test_blueprint_counts_as_the_create_call_it_stands_for(self):
        out = draft('''- hosts: all
  vars:
    bp: |
      entries:
        - model: authentik_core.group
          identifiers: {name: admins}
          attrs: {users: [1]}
        - model: authentik_core.user
          identifiers: {username: op}
''')
        got = apiscan.score(SCHEMA, OPERATIONS, out)
        self.assertEqual(sorted(got["correct"]), ["create group", "create user"])
        self.assertEqual(got["unevaluable"], ["set password"])     # an action a blueprint cannot be shown to do

    def test_blueprint_with_a_field_that_does_not_exist_is_wrong(self):
        out = draft('''- hosts: all
  vars:
    bp: |
      - model: authentik_core.group
        identifiers: {name: admins}
        attrs: {colour: red}
''')
        got = apiscan.score(SCHEMA, OPERATIONS, out)
        self.assertEqual(got["incorrect"], ["create group"])

    def test_file_names_and_comments_are_not_calls(self):
        out = draft('''# curl -X POST /api/v3/core/users/
- hosts: all
  vars:
    flow_file: terraform/lxc/flows/to/authentik-2.yaml
''')
        got = apiscan.score(SCHEMA, OPERATIONS, out)
        self.assertEqual(got["calls"], 0)
        self.assertEqual(len(got["omitted"]), 5)


class Indirect(unittest.TestCase):
    def test_a_route_held_in_a_variable_is_unevaluable_only_when_asked_for(self):
        out = draft('''- hosts: all
  vars: {service: authentik}
  tasks:
    - ansible.builtin.include_tasks: call.yml
      vars:
        ak_post_path: core/groups/
''')
        try:
            self.assertEqual(apiscan.score(SCHEMA, OPERATIONS, out)["omitted"].count("create group"), 1)
            apiscan.INDIRECT = True
            self.assertEqual(apiscan.score(SCHEMA, OPERATIONS, out)["unevaluable"], ["create group"])
        finally:
            apiscan.INDIRECT = False


if __name__ == "__main__":
    unittest.main()
