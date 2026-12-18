import tempfile
import unittest
from pathlib import Path

import run_candidate


class Scrub(unittest.TestCase):
    def test_synthetic_values_leave_logs_and_results_and_short_values_stay(self):
        with tempfile.TemporaryDirectory() as d:
            env, out = Path(d, "env"), Path(d, "out")
            env.mkdir(); (out / "logs").mkdir(parents=True)
            (env / "env.sh").write_text("export AUTHENTIK_2_API_TOKEN='tokenvalue1234567'\nexport PVE_ENV=pve-lab\nexport LAB_IP_X=10.99.0.5\n")
            (env / "api_token.secret").write_text("tokenvalue1234567\n")
            (env / "operator.secret").write_text("operatorpw-9876543\n")
            (out / "logs/pass1.log").write_text("Bearer tokenvalue1234567 and operatorpw-9876543 and pve-lab and 10.99.0.5\n")
            (out / "result.json").write_text('{"m": "tokenvalue1234567"}')
            n = run_candidate.scrub(out, env)
            self.assertEqual(n, 2)
            log = (out / "logs/pass1.log").read_text()
            self.assertNotIn("tokenvalue1234567", log)
            self.assertNotIn("operatorpw-9876543", log)
            self.assertIn("pve-lab", log)
            self.assertIn("10.99.0.5", log)
            self.assertIn("<secret:", (out / "result.json").read_text())


if __name__ == "__main__":
    unittest.main()
