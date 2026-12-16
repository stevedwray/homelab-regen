"""Is each task's packet complete: can a builder do the task from it alone?"""
import re
import unittest

from packet import WHOLE_LAB, guests, packet
from speclib import HERE, TASKS, column, query

PACKETS = {task: packet(task) for task in TASKS}
EACH = [(task, TASKS[task][0], text) for task, text in PACKETS.items()]


def part(text: str, title: str) -> str:
    """The body of one '## title...' block of the resolved facts."""
    found = re.search(rf"^## {re.escape(title)}[^\n]*\n\n(.*?)(?=^## |^---|\Z)", text, re.M | re.S)
    return found.group(1) if found else ""


class RepositoryAndTools(unittest.TestCase):
    """Packet version 3: the facts behavioural validation showed drafts getting wrong."""

    def test_the_layout_the_certificate_role_output_and_the_environment_are_stated(self):
        from speclib import environment_names
        text = PACKETS[9]
        self.assertIn("{{ playbook_dir }}/../../../../certs", text)
        self.assertIn("There is no certs folder under `terraform/`", text)
        self.assertIn("/etc/lxc-tls/tls.crt", text)
        self.assertIn("remote_src: true", text)
        listed = part(text, "Environment variables a deploy of this guest may read")
        for name, _kind, _note in environment_names("authentik"):
            self.assertIn(f"| {name} |", listed)
        self.assertIn("PVE_ENV", listed)

    def test_the_compose_module_parameters_are_listed_and_validate_is_not_one(self):
        text = part(PACKETS[9], "Parameters of community.docker.docker_compose_v2")
        self.assertIn("project_src", text)
        self.assertIn("There is no validate parameter", text)
        self.assertNotRegex(text.split(".\n\n")[0], r"\bvalidate\b(?!_)")

    def test_the_bootstrap_settings_are_among_what_the_server_container_must_receive(self):
        self.assertIn("AUTHENTIK_BOOTSTRAP_TOKEN", PACKETS[9])
        self.assertIn("container_setting(authentik, 'goauthentik/server', 'AUTHENTIK_BOOTSTRAP_PASSWORD')", PACKETS[9])

    def test_a_task_without_a_compose_guest_gets_no_compose_section_and_none_gets_the_api_facts(self):
        self.assertNotIn("Parameters of community.docker", PACKETS[1])
        for word in ("Bearer", "token_identifier", "authorization_flow", "search_full_directory"):   # API shapes: the documentation workflow's to supply
            self.assertNotIn(word, PACKETS[9], word)


class Packets(unittest.TestCase):
    def test_nothing_points_outside_the_packet(self):
        documents = [p.name for p in (HERE / "docs").glob("*.md") if not p.name.startswith("task-")]
        for task, service, text in EACH:
            with self.subTest(task=task):
                for word in ["ask.sh", "check.py", "check_roles", "FAIL"] + documents:
                    self.assertNotIn(word, text)
                self.assertEqual([], re.findall(r"\]\([^)]*spec/[^)]*\)", text), "a link into the repository")

    def test_every_cited_predicate_is_shown(self):
        for task, service, text in EACH:
            with self.subTest(task=task):
                missing = [f"{name}/{arity}" for name, arity in sorted(set(re.findall(r"\b([a-z][a-z_]*)/([1-6])\b", text)))
                           if query("[x]", f"current_predicate({name}/{arity})") and not re.search(rf"^{name}\(", text, re.M)]
                self.assertEqual([], missing)

    def test_dependencies_match_what_the_checker_expects(self):
        for task, service, text in EACH:
            with self.subTest(task=task):
                if not service:
                    continue
                expected = column("N", f"(depends_on({service}, P), stack_name(P, N) ; depends_on_stack({service}, N))")
                listed = part(text, "depends_on for stack.yaml").strip()
                self.assertEqual(set(expected or ["nothing"]), set(listed.split(", ")))

    def test_every_guest_a_record_names_is_enumerated(self):
        everyone = guests()
        for task, service, text in EACH:
            with self.subTest(task=task):
                table = part(text, "Guests")
                named = set()
                if service:
                    named = {row[0] for row in query("[S]", f"(connects({service}, S, _, _, _, _) ; "
                                                            f"connects(S, {service}, _, _, _, _)), value(S, stack, _)")}
                elif task in WHOLE_LAB:
                    named = set(everyone)
                for other in named | ({service} if service else set()):
                    for field in ("hostname", "stack", "read"):
                        self.assertIn(f" {everyone[other][field]} ", table, other)

    def test_log_task_lists_every_source_and_connection(self):
        text = PACKETS[13]
        connections = part(text, "Log connections")
        for source, in query("[S]", "connects(S, graylog, tcp, 514, _, _), value(S, stack, _)"):
            self.assertIn(f"| {guests()[source]['hostname']} | graylog-syslog-tcp |", connections)
        self.assertIn("| host-pve-lab |", connections)
        for source, kind in query("[S, K]", "log_source(S, K, _)"):
            self.assertIn(f"| {source} | {kind} |", part(text, "Log sources"))

    def test_every_variable_the_guest_needs_is_named(self):
        for task, service, text in EACH:
            with self.subTest(task=task):
                if not service:
                    continue
                names = part(text, "Variable names")
                for name in column("E", f"secret_variable({service}, _, E) ; forbidden_variable({service}, E)"):
                    self.assertIn(name, names)
                if query("[x]", f"proxy_use({service}, _, _)"):
                    self.assertIn(guests()["egress"]["read"], part(text, "The outbound proxy"))

    def test_sign_on_packet_gives_the_directory_base(self):
        self.assertIn("dc=ldap,dc=goauthentik,dc=io", PACKETS[9])


if __name__ == "__main__":
    unittest.main()
