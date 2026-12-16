"""Regression fixtures for check.py: one for every false positive and false negative found in real builder output
(2026-12-14/15), each as the smallest input that showed it. Values are made up; nothing runs against a system."""
import tempfile
import unittest
from pathlib import Path

import check
import packet


def assess(task: int, files: dict[str, str]) -> check.Report:
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "work"
        packet.make_workspace(task, work)
        out = work / f"output/task-{task:02d}"
        for name, body in files.items():
            (out / name).parent.mkdir(parents=True, exist_ok=True)
            (out / name).write_text(body)
        return check.assess(out, str(task))[0]


def found(report: check.Report, name: str) -> list[str]:
    return report.checks.get(name, {}).get("found", [])


PLAY = "terraform/lxc/ansible/playbooks/deploy-authentik-2.yml"


def authentik(env: str, server: str, database: str, head: str = "") -> dict:
    """A playbook writing an environment file and a compose file, in the shape the builders used."""
    compose = ("services:\n  postgresql:\n    image: docker.io/library/postgres:16-alpine\n    environment:\n"
               + "".join(f"      {l}\n" for l in database.split("\n"))
               + "  server:\n    image: ghcr.io/goauthentik/server:2026.8.5\n    environment:\n"
               + "".join(f"      {l}\n" for l in server.split("\n")))
    block = lambda body: "".join(f"          {l}\n" for l in body.rstrip("\n").split("\n"))
    return {PLAY: f"- hosts: all\n  vars:\n    env_file: /opt/a/.env\n{head}  tasks:\n"
                  "    - ansible.builtin.copy:\n        dest: \"{{ env_file }}\"\n        content: |\n" + block(env)
                  + "    - ansible.builtin.copy:\n        dest: /opt/a/docker-compose.yml\n        content: |\n" + block(compose)}


ENV = ("AUTHENTIK_SECRET_KEY={{ lookup('env', 'AUTHENTIK_2_SECRET_KEY') | mandatory('x') }}\n"
       "AUTHENTIK_POSTGRES_PASSWORD={{ lookup('env', 'AUTHENTIK_2_POSTGRES_PASSWORD') | mandatory('x') }}\n"
       "AUTHENTIK_BOOTSTRAP_PASSWORD={{ lookup('env', 'AUTHENTIK_2_BOOTSTRAP_PASSWORD') | mandatory('x') }}\n"
       "AUTHENTIK_BOOTSTRAP_TOKEN={{ lookup('env', 'AUTHENTIK_2_API_TOKEN') | mandatory('x') }}\n")
SERVER = ("AUTHENTIK_SECRET_KEY: ${AUTHENTIK_SECRET_KEY}\nAUTHENTIK_POSTGRESQL__PASSWORD: ${AUTHENTIK_POSTGRES_PASSWORD}\n"
          "AUTHENTIK_BOOTSTRAP_PASSWORD: ${AUTHENTIK_BOOTSTRAP_PASSWORD}\nAUTHENTIK_BOOTSTRAP_TOKEN: ${AUTHENTIK_BOOTSTRAP_TOKEN}")
DATABASE = "POSTGRES_PASSWORD: ${AUTHENTIK_POSTGRES_PASSWORD}"
SETTINGS = ("forbidden inputs", "compose variables", "container settings")


class Tooling(unittest.TestCase):
    def test_parameters_that_do_not_exist_the_certs_depth_and_until_true(self):
        play = ("- hosts: all\n  vars:\n    root: \"{{ playbook_dir }}/../../certs/homelab-root.pve-lab.crt\"\n  tasks:\n"
                "    - community.docker.docker_compose_v2:\n        project_src: /opt/a\n        validate: always\n"
                "    - ansible.builtin.uri:\n        url: https://x\n      register: r\n      until: true\n")
        report = assess(9, {PLAY: play})
        said = " ".join(found(report, "repository and tools"))
        self.assertIn("has no parameter validate", said)
        self.assertIn("`until: true` never waits", said)
        self.assertIn("4 levels above", said)

    def test_the_right_parameters_depth_and_a_real_until_pass(self):
        play = ("- hosts: all\n  vars:\n    root: \"{{ playbook_dir }}/../../../../certs/homelab-root.pve-lab.crt\"\n  tasks:\n"
                "    - community.docker.docker_compose_v2:\n        project_src: /opt/a\n        state: present\n"
                "    - ansible.builtin.uri:\n        url: https://x\n      register: r\n      until: r is succeeded\n")
        self.assertEqual(found(assess(9, {PLAY: play}), "repository and tools"), [])


class Authentik(unittest.TestCase):
    def test_software_setting_names_are_not_forbidden_reads(self):
        report = assess(9, authentik(ENV, SERVER, DATABASE))
        for name in SETTINGS:
            self.assertEqual(found(report, name), [], name)

    def test_reading_the_existing_labs_name_from_the_deploy_is_still_refused(self):
        env = ENV.replace("'AUTHENTIK_2_SECRET_KEY'", "'AUTHENTIK_SECRET_KEY'")
        self.assertEqual(found(assess(9, authentik(env, SERVER, DATABASE)), "forbidden inputs"),
                         ["reads a forbidden variable: AUTHENTIK_SECRET_KEY"])

    def test_renamed_settings_are_caught(self):          # Qwen4 repairing Flash-Next's draft
        renamed = lambda t: t.replace("AUTHENTIK_SECRET_KEY", "AK2_SECRET_KEY").replace("AUTHENTIK_POSTGRES_", "AK2_POSTGRES_")
        lines = found(assess(9, authentik(renamed(ENV), renamed(SERVER), renamed(DATABASE))), "container settings")
        self.assertIn("container server never receives AUTHENTIK_SECRET_KEY", " ".join(lines))

    def test_undefined_password_variable_is_caught(self):   # Qwen4 and Flash-Next, second task 9 drafts
        report = assess(9, authentik(ENV, SERVER, "POSTGRES_PASSWORD: ${AUTHENTIK_2_POSTGRES_PASSWORD}"))
        self.assertIn("AUTHENTIK_2_POSTGRES_PASSWORD", " ".join(found(report, "compose variables")))

    def test_a_compose_template_with_a_long_comment_is_still_read(self):   # Qwen4, first task 9 draft
        compose = ("{# a template comment\n   over: [two lines #}\nservices:\n  server:\n"
                   "    image: ghcr.io/goauthentik/server:2026.8.5\n    environment:\n"
                   + "".join(f"      {l}\n" for l in SERVER.split("\n")))
        files = {"terraform/lxc/ansible/playbooks/docker-compose.yml.j2": compose}
        self.assertNotEqual(assess(9, files).checks["container settings"]["status"], "untested")   # it was read

    def test_a_name_assembled_from_parts_is_read_as_the_name(self):
        head = "    key: \"{{ 'AUTHENTIK_' ~ 'SECRET_KEY' }}\"\n"
        server = SERVER.replace("AUTHENTIK_SECRET_KEY: ", "{{ key }}: ")
        report = assess(9, authentik(ENV, server, DATABASE, head))
        self.assertEqual(found(report, "container settings"), [])


class FalsePositives(unittest.TestCase):
    def test_a_warning_in_a_comment_is_not_a_read(self):
        report = assess(5, {"a.yml": "# never read STEP_CA_PASSWORD or LAB_IP_OPENBAO\nb: 1\n"})
        self.assertEqual(found(report, "forbidden inputs") + found(report, "existing lab"), [])

    def test_the_same_name_outside_a_comment_still_fails(self):
        report = assess(5, {"a.yml": "b: ${STEP_CA_PASSWORD}\nc: LAB_IP_OPENBAO\n"})
        self.assertTrue(found(report, "forbidden inputs") and found(report, "existing lab"))

    def test_an_environment_file_named_sh_needs_no_shebang(self):
        report = assess(13, {"env-additions.sh": "export LAB_IP_X='10.0.0.1'\nexport TF_VAR_lab_ip_x='10.0.0.1'\n"})
        self.assertEqual(found(report, "parses"), [])

    def test_a_real_script_is_still_shellchecked(self):
        report = assess(13, {"run.sh": "echo hello\n"})
        self.assertIn("SC2148", " ".join(found(report, "parses")))

    def test_a_setting_given_through_a_constant_variable(self):
        play = ("- hosts: all\n  vars:\n    daemon: true\n  roles:\n    - role: docker_base\n"
                "      vars:\n        docker_base_manage_daemon_json: \"{{ daemon }}\"\n")
        report = assess(3, {"terraform/lxc/ansible/playbooks/deploy-technitium-2.yml": play})
        self.assertNotIn("docker_base_manage_daemon_json", " ".join(found(report, "playbook content")))


    def test_a_read_with_a_fallback_needs_nothing_to_set_it(self):
        report = assess(3, {"a.py": 'import os\nROOT = os.environ.get("ROOT_CERT", "certs/a.crt")\n',
                            "b.yml": "k: \"{{ lookup('env', 'SEAL_ID') | default('x-1', true) }}\"\n"})
        self.assertEqual(found(report, "variables are set"), [])

    def test_an_empty_fallback_is_no_fallback(self):
        report = assess(3, {"b.yml": "k: \"{{ lookup('env', 'SEAL_ID') | default('') }}\"\n"})
        self.assertTrue(found(report, "variables are set"))

    def test_a_port_given_for_a_service_is_the_same_flow(self):
        record = ("destination: graylog-2\nflows:\n- {from: openbao-2, protocol: tcp, port: 514}\n"
                  "- {from: proxy-2, service: tcp/514}\n")
        lines = " ".join(found(assess(13, {"terraform/lxc/flows/to/graylog-2.yaml": record}), "flow records"))
        self.assertNotIn("openbao-2 ->", lines)
        self.assertNotIn("proxy-2 ->", lines)
        self.assertIn("harbor-2 ->", lines)


# one of the spec's policies as a builder wrote it: adjacent Python literals, joined only when Python reads them
SPLIT = ("POLICY = ('path \"sys/generate-root-token/attempt\" '\n"
         "          '{ capabilities = [\"create\", \"read\", \"update\", \"delete\", \"sudo\"] }\\n'\n"
         "          'path \"sys/generate-root-token/update\" '\n"
         "          '{ capabilities = [\"create\", \"update\", \"sudo\"] }')\n")


PLAYS = "- hosts: all\n"
CERT = ("  pre_tasks:\n    - ansible.builtin.stat: {path: \"certs/homelab-root.pve-lab.crt\"}\n"
        "      register: root\n      failed_when: not root.stat.exists\n"
        "    - ansible.builtin.assert: {that: [secret | length > 0]}\n")


class Settings(unittest.TestCase):
    def settings(self, body: str) -> list[str]:
        return found(assess(9, {PLAY: PLAYS + body}), "settings take effect")

    def test_environment_under_a_roles_vars_sets_nothing(self):          # Flash-Next, packet v2, task 9
        self.assertTrue(self.settings("  roles:\n    - role: lxc_tls\n      vars:\n        environment: {https_proxy: x}\n"))

    def test_environment_under_include_role_vars_sets_nothing(self):
        self.assertTrue(self.settings("  tasks:\n    - ansible.builtin.include_role: {name: lxc_tls}\n"
                                      "      vars:\n        environment: {https_proxy: x}\n"))

    def test_forms_that_do_take_effect_pass(self):
        self.assertEqual(self.settings(
            "  roles:\n    - role: lxc_tls\n      environment: {https_proxy: x}\n  tasks:\n"
            "    - ansible.builtin.include_role:\n        name: lxc_tls\n        apply:\n          environment: {https_proxy: x}\n"
            "    - ansible.builtin.import_role: {name: lxc_tls}\n      environment: {https_proxy: x}\n"), [])

    def test_a_second_vars_block_is_reported(self):          # the hand-written task 7 example
        report = assess(9, {PLAY: PLAYS + "  vars: {a: 1}\n  tasks: []\n  vars: {b: 2}\n"})
        self.assertIn("duplicate key 'vars'", " ".join(found(report, "duplicate keys")))


class Order(unittest.TestCase):
    def order(self, body: str) -> list[str]:
        return found(assess(9, {PLAY: PLAYS + body}), "execution order")

    def test_the_spec_order_passes(self):
        self.assertEqual(self.order(
            CERT + "  roles:\n    - lxc_base\n    - docker_base\n    - lxc_tls\n  tasks:\n"
            "    - ansible.builtin.shell: pg_dump x\n    - ansible.builtin.command: docker compose up -d\n"
            "    - ansible.builtin.include_role: {name: unattended_upgrades}\n"), [])

    def test_updates_listed_under_roles_run_before_the_tasks(self):      # Flash-Next, both packets
        got = self.order(CERT + "  roles:\n    - lxc_base\n    - unattended_upgrades\n  tasks:\n"
                         "    - ansible.builtin.command: docker compose up -d\n")
        self.assertIn("unattended_upgrades must be applied last", " ".join(got))

    def test_checks_placed_after_the_roles_are_too_late(self):
        got = " ".join(self.order("  roles:\n    - lxc_base\n  tasks:\n"
                                  "    - ansible.builtin.stat: {path: certs/homelab-root.pve-lab.crt}\n"
                                  "    - ansible.builtin.assert: {that: [secret]}\n"))
        self.assertIn("root certificate is not checked before the first role", got)
        self.assertIn("nothing asserts the secrets", got)

    def test_a_step_that_only_mentions_a_role_does_not_place_it(self):   # task 3: step 1 names the certificate role
        report = assess(3, {"terraform/lxc/ansible/playbooks/deploy-technitium-2.yml":
                            PLAYS + CERT + "  roles:\n    - lxc_base\n    - docker_base\n    - portainer_agent_retire\n"
                                           "    - lxc_tls\n"})
        self.assertEqual([l for l in found(report, "execution order") if "lxc_tls" in l], [])

    def test_roles_out_of_step_order_and_a_late_dump(self):
        got = " ".join(self.order(CERT + "  roles:\n    - lxc_tls\n    - lxc_base\n  tasks:\n"
                                  "    - community.docker.docker_compose_v2: {project_src: /opt/a}\n"
                                  "    - ansible.builtin.shell: pg_dump x\n"))
        self.assertIn("role lxc_base (step 3) must run before role lxc_tls (step 5)", got)
        self.assertIn("started before the database is dumped", got)


STACK = "terraform/lxc/stacks/authentik-2-stack/stack.yaml"


class Placement(unittest.TestCase):
    def test_a_file_in_the_wrong_folder_is_misplaced_not_missing(self):  # Flash-Next, both packets
        report = assess(9, {"stacks/authentik-2-stack/stack.yaml": "hostname: wrong\n"})
        files = " ".join(found(report, "files"))
        self.assertIn(f"misplaced file (stack.yaml): {STACK} is at stacks/authentik-2-stack/stack.yaml", files)
        self.assertIn("missing file (contract)", files)
        self.assertTrue(found(report, "stack.yaml"), "the misplaced file is still read")

    def test_a_guests_addition_under_another_name_is_found(self):
        report = assess(9, {"guests.yaml.entry": "- name: authentik-2\n  vmid: 1\n"})
        self.assertIn("is at guests.yaml.entry", " ".join(found(report, "files")))
        self.assertTrue(found(report, "guests.yaml"), "its values are judged too")


class PythonAndShell(unittest.TestCase):
    def missing(self, source: str) -> list[str]:
        return found(assess(5, {"bootstrap/configure.py": source}), "literal spec text")

    def test_a_policy_split_across_python_literals_is_as_written(self):   # Flash-Next, packet v2, task 5
        self.assertNotIn("policy breakglass is not written as the spec gives it", self.missing(SPLIT))

    def test_a_split_policy_with_a_capability_removed_still_fails(self):
        self.assertIn("policy breakglass is not written as the spec gives it",
                      self.missing(SPLIT.replace('"delete", ', "")))

    def test_a_shell_builtin_is_not_an_unset_variable(self):   # Flash-Next, packet v1, task 5
        report = assess(5, {"bootstrap/generate.sh": '#!/usr/bin/env bash\nhere="$(dirname "${BASH_SOURCE[0]}")"\n'})
        self.assertEqual([l for l in found(report, "variables are set") if "BASH_SOURCE" in l], [])


class FalseNegatives(unittest.TestCase):
    def test_a_variable_nothing_sets_fails(self):
        report = assess(3, {"a.yml": "url: \"{{ lookup('env', 'LAB_PROXY_URL') }}\"\n"})
        self.assertIn("LAB_PROXY_URL", " ".join(found(report, "variables are set")))

    def test_the_proxy_name_the_packet_mentions_is_still_set_by_nothing(self):   # Flash-Next task 9, after review
        play = "- hosts: all\n  vars:\n    p: \"{{ lookup('env', 'http_proxy') | mandatory('x') }}\"\n  tasks: []\n"
        self.assertIn("http_proxy", " ".join(found(assess(9, {PLAY: play}), "variables are set")))

    def test_an_address_written_in_place_of_its_variable_fails(self):   # reviews replacing a read with a literal
        play = "- hosts: all\n  vars:\n    p: http://192.168.30.19:3128\n  tasks: []\n"
        self.assertIn("LAB_IP_EGRESS_2", " ".join(found(assess(9, {PLAY: play}), "addresses from variables")))
        env = {".env.pve-lab": "export LAB_IP_EGRESS_2='192.168.30.19'\n"}
        self.assertEqual(found(assess(9, env), "addresses from variables"), [])

    def test_task_13_with_only_a_gap_list_fails(self):
        report = assess(13, {"GAPS.md": "none\n"})
        self.assertTrue(found(report, "forwarding role") and found(report, "log sources") and found(report, "flow records"))

    def test_a_playbook_outside_the_usual_folder_is_still_found(self):
        report = assess(13, {"playbooks/deploy-graylog-2.yml": "- hosts: all\n  tasks: []\n"})
        self.assertNotEqual(report.checks["ansible syntax"]["status"], "inapplicable")

    def test_what_cannot_be_run_is_untested_not_passed(self):
        report = assess(3, {"GAPS.md": "x\n"})
        for name in ("playbook content", "compose variables", "stack.yaml"):
            self.assertEqual(report.checks[name]["status"], "untested", name)


if __name__ == "__main__":
    unittest.main()
