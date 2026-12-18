import tempfile
import unittest
from pathlib import Path

import scan_error_acceptance as scan

PLAY = """
- hosts: all
  tasks:
    - name: create
      ansible.builtin.uri:
        url: "{{ base }}/api/v3/flows/instances/"
        method: POST
        status_code: [201, 400]
    - name: look up again
      ansible.builtin.uri:
        url: "{{ base }}/api/v3/flows/instances/?slug=x"
        method: GET
        status_code: 200
    - name: fine
      ansible.builtin.uri:
        url: "{{ base }}/api/v3/core/users/"
        method: POST
        status_code: 201
    - name: bare
      ansible.builtin.uri:
        url: "{{ base }}/api/v3/providers/ldap/"
        method: POST
        status_code: [201, 400]
"""


class Scan(unittest.TestCase):
    def test_finds_error_codes_and_whether_a_later_get_checks_the_state(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "p.yml").write_text(PLAY)
            rows = scan.scan(Path(d))
        self.assertEqual([r["task"] for r in rows], ["create", "bare"])
        self.assertEqual([r["later_get_of_same_collection"] for r in rows], [True, False])
        self.assertEqual(rows[0]["error_codes_accepted"], [400])


if __name__ == "__main__":
    unittest.main()
