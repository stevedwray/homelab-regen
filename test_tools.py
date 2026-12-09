"""Tests of packet.py and check.py. All values are made up; nothing is run against a system."""
import tempfile
import unittest
from pathlib import Path

import yaml

import check
import packet
from speclib import TASKS, column, one, query

CHECKSUMS = column("C", "checksum(step_ca, _, _, C)")


def sample(root: Path) -> Path:
    """A workspace holding the smallest step_ca output that the checker must accept. Not a working deployment."""
    work = root / "work"
    packet.make_workspace(1, work)
    out = work / "output/task-01"
    stack = out / "terraform/lxc/stacks/step-ca-2-stack"
    doc = {k: v for k, v in query("[K, V]", "expected(step_ca, K, V), \\+ member(K, [zone, depends_on, provides])")}
    for key in ("apt_cacher_host",):
        doc[key] = ""
    doc["portainer_agent"] = False
    doc.update(ip_address="${lab_ip_step_ca_2}/24", gateway="${lab_gw_mgmt}", dns_server="${lab_gw_mgmt}",
               network={"zone": "mgmt_seg"}, depends_on=["egress-2-stack"],
               provides=[{"service": "step-ca-acme", "port": 443, "protocol": "tcp"}])
    write(stack / "stack.yaml", yaml.safe_dump(doc))
    write(stack / "STACK_CONTRACT.md", "contract\n")
    write(stack / "smoke-test.sh", "#!/usr/bin/env bash\nset -euo pipefail\ntrue\n").chmod(0o755)
    write(out / "terraform/lxc/environments/pve-lab/step-ca-2-stack/terragrunt.hcl", "include \"root\" {}\n")
    write(out / "terraform/lxc/flows/guests.yaml", yaml.safe_dump(
        [{"name": "step-ca-2", "node": "pve-lab", "vmid": 20018, "zone": 12, "blocking": True}]))
    records = {}
    for n, (service, source, name) in enumerate(query(
            "[D, F, N]", "flow_in(D, F, N, _), (D == step_ca ; F == 'step-ca-2')")):
        destination = one("H", f"value({service}, hostname, H)")
        record = {"id": f"fw-{n}", "from": source, "why": "w", "status": "proposed", "trigger": "runtime", "evidence": ["spec"]}
        if "/" in name:
            protocol, port = name.split("/")
            record.update(protocol=protocol, port=int(port))
        else:
            record["service"] = name
        records.setdefault(destination, []).append(record)
    for destination, rows in records.items():
        write(out / f"terraform/lxc/flows/to/{destination}.yaml", yaml.safe_dump({"destination": destination, "flows": rows}))
    write(out / ".env.pve-lab", "export LAB_IP_STEP_CA_2='192.168.20.18'\nexport TF_VAR_lab_ip_step_ca_2='192.168.20.18'\n")
    write(out / "GAPS.md", "none\n")
    play = [{"hosts": "all", "become": True, "gather_facts": False,
             "vars": {"monitoring_enabled": False,
                      "words": ["02egress", "https_proxy", "no_proxy", "STEP_CA_2_PASSWORD", "STEP_CA_2_PROVISIONER_PASSWORD",
                                *CHECKSUMS]},
             "roles": column("R", "uses_role(step_ca, R)")}]
    for name, value in query("[N, V]", "setting(step_ca, N, V)"):
        play[0]["vars"][name] = {"true": True, "false": False}.get(value, value)
    write(out / "terraform/lxc/ansible/playbooks/deploy-step-ca-2.yml", yaml.safe_dump(play))
    return out


def write(path: Path, content: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)
    return path


class ToolsTest(unittest.TestCase):
    def failures(self, change=None) -> str:
        with tempfile.TemporaryDirectory() as tmp:
            out = sample(Path(tmp))
            if change:
                change(out)
            return "\n".join(check.check(out, "1")[0])

    def test_every_task_has_a_packet_with_its_task_sheet(self):
        for task, (service, _) in TASKS.items():
            text = packet.packet(task)
            self.assertIn(f"# Task {task}:", text)
            if service:
                self.assertIn(f"spec/stacks/{service}.pl", text)

    def test_a_correct_output_passes(self):
        self.assertEqual(self.failures(), "")

    def test_breakages_are_reported(self):
        play = "terraform/lxc/ansible/playbooks/deploy-step-ca-2.yml"

        def replace(file, old, new):
            def change(out):
                body = (out / file).read_text()
                self.assertIn(old, body)
                (out / file).write_text(body.replace(old, new))
            return change

        marked = one("M", "marker(M)") + "x" * 24   # assembled here, so this file holds no marked value
        cases = {
            "stack.yaml": replace("terraform/lxc/stacks/step-ca-2-stack/stack.yaml", "memory: 1024", "memory: 2048"),
            "blocking": replace("terraform/lxc/flows/guests.yaml", "blocking: true", "blocking: false"),
            "flow record missing": lambda out: (out / "terraform/lxc/flows/to/step-ca-2.yaml").unlink(),
            "outbound proxy": replace(play, "no_proxy", "nothing"),
            "forbidden variable": replace(play, "words:", "other: ${STEP_CA_PASSWORD}\n    words:"),
            "marked value": lambda out: write(out / "notes.txt", marked),
            "outside the output folder": lambda out: write(out.parent.parent / "stray.py", "x = 1\n"),
            "does not parse": lambda out: write(out / "bad.sh", "if then\n"),
        }
        for expected, change in cases.items():
            self.assertIn(expected, self.failures(change), expected)

    def test_writing_a_forbidden_name_as_a_key_is_not_reading_it(self):
        play = "terraform/lxc/ansible/playbooks/deploy-step-ca-2.yml"

        def change(out):
            body = (out / play).read_text()
            (out / play).write_text(body.replace("words:", "other: STEP_CA_PASSWORD=x\n    words:"))
        self.assertNotIn("forbidden", self.failures(change))

    def test_output_that_ansible_would_run_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = sample(Path(tmp))
            write(out / "library/x.py", "x = 1\n")
            found = check.syntax_check(out, out / "terraform/lxc/ansible/playbooks/deploy-step-ca-2.yml", None, [])
            self.assertIn("load as code", found[0])


if __name__ == "__main__":
    unittest.main()
