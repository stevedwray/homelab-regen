import subprocess
import tempfile
import unittest
from pathlib import Path

import check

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
template_name: debian-13.1-2-docker-template.tar.gz
ansible_playbook: deploy-step-ca-2
network: {zone: mgmt_seg}
provides: [{service: step-ca-acme, port: 443, protocol: tcp}]
"""


def ask(goal: str) -> str:
    return subprocess.run([str(HERE / "ask.sh"), goal], capture_output=True, text=True, check=True, timeout=60).stdout.strip()


class SpecTest(unittest.TestCase):
    def test_cycle_without_exceptions_and_order_with_them(self):
        self.assertEqual(ask("build_order([], L)"), "false")
        self.assertEqual(ask("build_order(L)"),
                         "build_order([[step_ca],[openbao],[apt_cacher,technitium],[authentik,ci_runner,graylog,harbor,proxy]])")

    def test_before_openbao_is_only_step_ca(self):
        self.assertEqual(ask("before(openbao, P)"), "before(openbao,[step_ca])")

    def test_every_requirement_is_met_by_a_decision(self):
        self.assertEqual(ask("requirement(R, _), \\+ meets(_, R)"), "false")

    def test_output_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "stack.yaml"
            f.write_text(GOOD)
            self.assertEqual(check.mismatches(f), "")
            f.write_text(GOOD.replace("memory: 1024", "memory: 2048"))
            self.assertIn("memory", check.mismatches(f))


if __name__ == "__main__":
    unittest.main()
