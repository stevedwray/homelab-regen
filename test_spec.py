import subprocess
import tempfile
import unittest
from pathlib import Path

import check
import check_roles

HERE = Path(__file__).resolve().parent
GOOD = """hostname: step-ca-2
vmid: 20018
cores: 1
memory: 1024
swap: 512
rootfs_size: 8
storage_profile: platform-default
deployment_tier: platform
portainer_agent: false
apt_cacher_host: ''
template_name: debian-13.1-2-docker-template.tar.gz
ansible_playbook: deploy-step-ca-2
network: {zone: mgmt_seg}
depends_on: [egress-2-stack]
provides: [{service: step-ca-acme, port: 443, protocol: tcp}]
"""


def ask(goal: str) -> str:
    return subprocess.run([str(HERE / "ask.sh"), goal], capture_output=True, text=True, check=True, timeout=60).stdout.strip()


class SpecTest(unittest.TestCase):
    def test_spec_loads_without_errors(self):
        run = subprocess.run([str(HERE / "ask.sh"), "true"], capture_output=True, text=True, timeout=60)
        self.assertEqual(run.stderr, "")

    def test_cycle_without_exceptions_and_order_with_them(self):
        self.assertEqual(ask("build_order([], L)"), "false")
        self.assertEqual(ask("build_order(L)"),
                         "build_order([[egress],[step_ca],[openbao],[apt_cacher],[technitium],[authentik,harbor,proxy],[ci_runner,graylog]])")

    def test_before_openbao_is_only_step_ca(self):
        self.assertEqual(ask("before(openbao, P)"), "before(openbao,[egress,step_ca])")

    def test_every_requirement_is_met_by_a_decision(self):
        self.assertEqual(ask("requirement(R, _), \\+ meets(_, R)"), "false")

    def test_base_role_never_reads_a_forbidden_variable_or_enrols_monitoring(self):
        self.assertEqual(ask("forbidden_read(step_ca, R, V)"), "false")
        self.assertEqual(ask("runs_role(step_ca, node_exporter)"), "false")
        self.assertEqual(ask("runs_role(step_ca, rsyslog_forward)"), "false")

    def test_output_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "stack.yaml"
            f.write_text(GOOD)
            self.assertEqual(check.mismatches(f), "")
            f.write_text(GOOD.replace("memory: 1024", "memory: 2048"))
            self.assertIn("memory", check.mismatches(f))

    def test_new_ca_never_uses_another_cas_password_variables(self):
        self.assertEqual(ask("requires_secret(step_ca, S, _), \\+ secret_variable(step_ca, S, _)"), "false")
        self.assertEqual(ask("secret_variable(step_ca, _, V), forbidden_variable(step_ca, V)"), "false")

    def test_no_guest_borrows_from_the_existing_lab(self):
        self.assertEqual(ask("borrowed(S, K, V)"), "false")
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "play.yml").write_text("a: LAB_IP_APT_CACHER\nb: lab_ip_apt_cacher_2\n")
            self.assertEqual(check.borrowed(Path(tmp)), "borrowed from the existing lab: play.yml: LAB_IP_APT_CACHER\n")

    def test_every_guest_is_on_the_new_node_and_its_zones(self):
        self.assertEqual(ask("value(S, node, N), \\+ node(N)"), "false")
        self.assertEqual(ask("zone(S, Z), value(S, stack, _), \\+ node_zone(Z, _)"), "false")

    def test_each_service_file_keeps_its_own_facts(self):
        for service, last in (("step_ca", "14"), ("apt_cacher", "10"), ("technitium", "14")):
            self.assertTrue(ask(f"aggregate_all(count, step({service}, _, _), N)").endswith(f",{last})"))
            self.assertEqual(ask(f"forbidden_read({service}, R, V)"), "false")
            self.assertEqual(ask(f"requires_secret({service}, S, _), \\+ secret_variable({service}, S, _)"), "false")

    def test_every_fetching_guest_says_where_its_proxy_is_set(self):
        self.assertEqual(ask("fetches(S, _, _, _), S \\== egress, \\+ proxy_use(S, _, _)"), "false")
        self.assertEqual(ask("proxy_use(S, Place, _), Place \\== package_cache_upstream, "
                             "\\+ (step(S, _, T), sub_atom(T, _, _, _, 'proxy_use/3'))"), "false")

    def test_every_log_source_may_reach_the_log_server(self):
        self.assertEqual(ask("log_source(S, _, _), S \\== graylog, S \\== 'pve-lab', \\+ connects(S, graylog, tcp, 514, _, _)"), "false")
        self.assertEqual(ask("value(S, stack, _), \\+ log_source(S, system, _)"), "false")

    def test_sign_on_consumers_reach_the_proxy_and_share_a_secret(self):
        self.assertEqual(ask("signon_app(_, S, _), \\+ connects(S, proxy, tcp, 443, _, _)"), "false")
        self.assertEqual(ask("signon_app(_, S, _), secret_variable(S, oidc_client_secret, V), \\+ secret_variable(authentik, _, V)"), "false")

    def test_every_connection_is_consistent(self):
        # a deploy cannot use a guest that is not built yet
        self.assertEqual(ask("connects(A, B, _, _, deploy, _), guest(A), guest(B), \\+ reaches([e1, e2], A, B)"), "false")
        # every dependency on a guest's service has the connection that carries it (secrets go through the workstation)
        self.assertEqual(ask("depends_on(A, B), \\+ connects(A, B, _, _, _, _), \\+ member(B, [apt_cacher, step_ca, technitium]), A \\== ci_runner"), "false")
        # what is connected to is listening there
        self.assertEqual(ask("connects(_, B, Pr, P, _, _), guest(B), P =\\= 22, \\+ provides(B, _, P, Pr)"), "false")
        self.assertEqual(ask("uses_role(A, lxc_tls), \\+ connects(A, step_ca, tcp, 443, _, _)"), "false")
        # every named external set exists, and every guest can be deployed and can resolve names
        self.assertEqual(ask("connects(_, internet(S), _, _, _, _), \\+ external(S, _)"), "false")
        self.assertEqual(ask("guest(G), \\+ (allowed_in(G, workstation, tcp, 22, _, _), allowed_out(G, router, udp, 53, _, _))"), "false")
        self.assertEqual(ask("guest(G), \\+ (allowed_out(G, apt_cacher, _, _, _, _) ; fetches(G, debian, _, _) ; G == egress)"), "false")
        # only the outbound proxy reaches the internet over the web
        self.assertEqual(ask("allowed_out(G, internet(_), tcp, P, _, _), member(P, [80, 443]), G \\== egress"), "false")

    def test_every_core_service_is_specified(self):
        self.assertEqual(ask("service(S, _, _), \\+ (value(S, stack, _), step(S, 1, _), smoke_test(S, _))"), "false")
        self.assertEqual(ask("value(S, stack, _), forbidden_read(S, R, V)"), "false")
        self.assertEqual(ask("requires_secret(S, X, _), \\+ secret_variable(S, X, _)"), "false")
        self.assertEqual(ask("secret_variable(_, _, V), \\+ store_entry(_, V, _)"), "false")
        for key in ("vmid", "address", "conntrack_zone"):
            self.assertEqual(ask(f"value(S, {key}, V), value(T, {key}, V), S @< T"), "false")

    def test_role_check_reports_a_change_in_the_code(self):
        with tempfile.TemporaryDirectory() as repo:
            def git(*args):
                subprocess.run(["git", "-C", repo, "-c", "user.name=test", "-c", "user.email=test@example.invalid", *args],
                               check=True, capture_output=True, timeout=60)
            tasks = Path(repo) / check_roles.ROLES / "portainer_agent_retire/tasks/main.yml"
            tasks.parent.mkdir(parents=True)
            tasks.write_text("# lookup('env', 'ONLY_IN_A_COMMENT')\n- debug: {msg: \"{{ lookup('env', 'NEW_VARIABLE') }}\"}\n")
            git("init", "-q")
            git("add", "-A")
            git("commit", "-qm", "x")
            found = [p for p in check_roles.problems(repo, "HEAD") if p.startswith("portainer_agent_retire:")]
            self.assertTrue(any("NEW_VARIABLE" in p for p in found), found)
            self.assertTrue(any("changed since" in p for p in found), found)
            self.assertFalse(any("ONLY_IN_A_COMMENT" in p for p in found), found)


if __name__ == "__main__":
    unittest.main()
