"""The exact-value check: its list comes from the spec, it finds seeded damage, and it leaves honest drafts alone."""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import exact_values as ev  # noqa: E402
from ladder import build_packet  # noqa: E402

REFERENCE = HERE.parent / "ladder/reference"


class FromTheSpecification(unittest.TestCase):
    def test_every_value_stands_in_the_packet_the_model_was_given(self):
        for task in (31, 32, 33):
            packet = build_packet.packet(task)
            for value, where in ev.specified(task).items():
                self.assertIn(value, packet, (task, where))

    def test_the_values_a_person_would_name_are_found(self):
        for task, values in ((31, ["APT_CACHER_2_ADMIN_PASSWORD", "3142", "3128", "/etc/apt-cacher-ng/security.conf", "AdminAuth:", "Proxy:"]),
                             (32, ["docker.io/library/postgres:16-alpine", "AUTHENTIK_POSTGRES_PASSWORD", "999:1000", "redis-server --save 60 1", "/opt/authentik-stack/.env"]),
                             (33, ["docker.io/library/traefik:v3.7.18", "ladder-backend", "ladder-app", "/opt/proxy-stack/dynamic/routes.yml", "APP_TLS_KEY_FILE"])):
            self.assertLessEqual(set(values), set(ev.specified(task)))

    def test_modes_and_owners(self):
        self.assertEqual(ev.file_rules(31)["/etc/apt-cacher-ng/security.conf"], {"owner": "root", "group": "apt-cacher-ng", "mode": "0640", "step": 5})
        self.assertEqual(ev.file_rules(31)["/var/cache/apt-cacher-ng"]["owner"], "apt-cacher-ng")
        self.assertEqual(ev.file_rules(32)["/opt/authentik-stack/.env"]["mode"], "0600")
        self.assertEqual({k: v["mode"] for k, v in ev.file_rules(33).items()},
                         {"/opt/proxy-stack": "0750", "/opt/proxy-stack/dynamic": "0755", "/opt/proxy-stack/certs": "0750",
                          "/opt/proxy-stack/certs/app.crt": "0644", "/opt/proxy-stack/certs/app.key": "0600"})


class Drafts(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def changed(self, level: int, old: str, new: str) -> dict:
        tree = self.tmp / "t"
        shutil.rmtree(tree, ignore_errors=True)
        shutil.copytree(REFERENCE / f"l{level}", tree)
        hits = 0
        for p in tree.rglob("*"):
            if p.is_file() and old in p.read_text():
                hits += 1
                p.write_text(p.read_text().replace(old, new))
        self.assertTrue(hits, f"{old} is not in the reference")
        return ev.compare(30 + level, tree)

    def test_the_references_are_exact(self):
        for level in (1, 2, 3):
            r = ev.compare(30 + level, REFERENCE / f"l{level}")
            self.assertEqual((r["exact"], r["damaged"], r["different"], r["not_seen"]), (r["specified"], [], [], []), level)

    def test_seeded_damage_is_found_with_its_source(self):
        for level, good, bad in ((2, "AUTHENTIK_POSTGRES_PASSWORD", "AUTHENTIK_POSTG…WORD"), (2, "AUTHENTIK_POSTGRES_PASSWORD", "AUTHENTIK_POSTGRES_PASWORD"),
                                 (2, "postgres:16-alpine", "postgres:16-alpin"), (3, "ladder-backend", "ladder-bakcend"), (3, "traefik:v3.7.18", "traefik:v3.7.8"),
                                 (1, "LAB_IP_EGRESS_2", "LAB_IP_EGRES_2"), (1, "security.conf", "securty.conf")):
            r = self.changed(level, good, bad)
            self.assertTrue(r["damaged"], bad)
            self.assertTrue(all(good in d["specified"] and d["source"] for d in r["damaged"]), (bad, r["damaged"]))

    def test_a_wrong_mode_or_owner_is_different_not_damaged(self):
        r = self.changed(1, '"0640"', '"0644"')
        self.assertEqual([(d["what"], d["specified"], d["draft"]) for d in r["different"]], [("mode", "0640", "0644")])
        self.assertEqual(r["damaged"], [])
        self.assertEqual(self.changed(1, '"0640"', "0640")["different"], [])          # YAML reads the unquoted number as octal

    def test_a_missing_value_is_only_not_seen(self):
        r = self.changed(1, ":3128", ":{{ port }}")
        self.assertEqual(([d["specified"] for d in r["not_seen"]], r["damaged"]), (["3128"], []))

    def draft(self, text: str, task: int = 32) -> dict:
        (self.tmp / "d").mkdir(exist_ok=True)
        (self.tmp / "d/deploy.yml").write_text(text)
        (self.tmp / "d/GAPS.md").write_text("AUTHENTIK_POSTGRES_PASWORD redis-server --save 60 1\n")
        return ev.compare(task, self.tmp / "d")

    def test_the_drafts_own_account_and_its_comments_do_not_count(self):
        r = self.draft("# docker.io/library/redis:alpine\n- hosts: all\n  tasks:\n    - ansible.builtin.debug: {msg: x}\n")
        self.assertEqual((r["exact"], r["damaged"]), (0, []))

    def test_variables_loops_lists_and_embedded_compose_are_read(self):
        r = self.draft("""
- hosts: all
  vars: {stack: /opt/authentik-stack}
  tasks:
    - ansible.builtin.copy:
        dest: "{{ item.path }}"
        mode: "{{ item.mode }}"
        content: x
      loop:
        - {path: "{{ stack }}/.env", mode: "0644"}
    - ansible.builtin.copy:
        dest: "{{ stack }}/docker-compose.yml"
        content: |
          services:
            redis:
              image: docker.io/library/redis:alpine
              command: ["redis-server", "--save", "60", "1"]
""")
        missing = {d["specified"] for d in r["not_seen"]}
        self.assertFalse(missing & {"/opt/authentik-stack/.env", "/opt/authentik-stack/docker-compose.yml", "redis-server --save 60 1", "docker.io/library/redis:alpine"}, missing)
        self.assertEqual([(d["path"], d["draft"]) for d in r["different"]], [("/opt/authentik-stack/.env", "0644")])

    def test_similar_names_that_the_specification_also_has_are_not_damage(self):
        r = self.draft("- hosts: all\n  tasks:\n    - ansible.builtin.debug: {msg: \"AUTHENTIK_POSTGRES_PASSWORD AUTHENTIK_2_POSTGRES_PASSWORD /opt/authentik-stack\"}\n")
        self.assertEqual(r["damaged"], [])


class Distance(unittest.TestCase):
    def test_edits(self):
        self.assertEqual([ev.distance("abcd", x) for x in ("abcd", "abd", "abdc", "xbcd", "xycd", "wxyz", "abcdefgh")], [0, 1, 1, 1, 2, 3, 3])


if __name__ == "__main__":
    unittest.main()
