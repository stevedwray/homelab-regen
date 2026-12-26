"""What the capture keeps, what it leaves out, and that a real Claude Code session is captured whole."""
import argparse
import gzip
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import autorepair
import capture
import run
import standin
from proxy import Proxy
from tools import TOOLS

KEY = "dry-run-key-0123456789"
# Built from parts so that no scanner takes this file for one that holds a key.
PEM = "-----BEGIN " + "PRIVATE KEY-----\nAAAA\nBBBB\n-----END " + "PRIVATE KEY-----"


class Kept(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.path = self.tmp / capture.NAME

    def test_the_request_and_the_raw_reply_are_kept_and_the_metadata_is_not(self):
        c = capture.Capture(self.path, KEY)
        for n in range(2):
            self.assertIsNone(c.write("/v1/messages?beta=true", {"messages": [{"role": "user", "content": "ä"}], "temperature": 0.7, "metadata": {"user_id": "device_abc"}}, 200, b"event: x\ndata: {}\n\n", None, 0))
        first, second = capture.read(self.path)
        self.assertEqual((first["n"], second["n"], first["status"], first["path"]), (1, 2, 200, "/v1/messages"))
        self.assertEqual(first["request"], {"messages": [{"role": "user", "content": "ä"}], "temperature": 0.7})
        self.assertEqual(first["reply"], "event: x\ndata: {}\n\n")
        self.assertTrue(first["metadata_left_out"])
        self.assertNotIn("device_abc", gzip.open(self.path, "rt").read())
        self.assertEqual(oct(self.path.stat().st_mode & 0o777), "0o600")

    def test_credentials_are_replaced_and_counted(self):
        text = f"{KEY} Authorization: Bearer abcdefghijklmnopqrstuv sk-ant-abcdefghijklmnopqrst someone@example.org {PEM} end"
        c = capture.Capture(self.path, KEY)
        c.write("/v1/messages", {"messages": [{"role": "user", "content": [{"type": "text", "text": text}]}]}, 200, text.encode(), None, 0)
        raw = gzip.open(self.path, "rt").read()
        for secret in (KEY, "abcdefghijklmnopqrst", "someone@", "AAAA"):
            self.assertNotIn(secret, raw)
        self.assertEqual(capture.read(self.path)[0]["redactions"], {"server_key": 2, "private_key": 2, "bearer": 2, "api_key": 2, "email": 2})
        self.assertIn(" end", capture.read(self.path)[0]["reply"])

    def test_ordinary_task_text_is_not_touched(self):
        text = "docker.io/library/postgres:16-alpine 999:1000 AdminAuth: admin:<password> {{ lookup('env', 'X') }} @every -----BEGIN CERTIFICATE-----"
        found = {}
        self.assertEqual(capture.Capture(self.path, "none").clean(text + " none", found), text + " none")
        self.assertEqual(found, {})

    def test_a_capture_that_cannot_write_says_so_and_does_not_raise(self):
        c = capture.Capture(self.path, KEY)
        c.path = self.tmp / "missing" / "x"
        self.assertIn("FileNotFoundError", c.write("/v1/messages", {}, 200, b"", None, 0))

    def test_without_a_path_nothing_is_kept(self):
        p = Proxy(str(self.tmp / "s"), "http://127.0.0.1:1", KEY, {})
        self.addCleanup(p.server_close)
        self.assertIsNone(p.capture)


@unittest.skipUnless(shutil.which("bwrap") and TOOLS["claude"].binary.is_file(), "bwrap or claude not installed")
class RealSession(unittest.TestCase):
    """Claude Code itself in the sandbox against the stand-in model: no GPU."""

    def setUp(self):
        self.server = standin.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.url = f"http://127.0.0.1:{self.server.server_port}"

    def judge(self, path: Path, stats: dict):
        records = capture.read(path)
        self.assertEqual(len(records), len(self.server.seen))
        self.assertEqual(len(records), stats["requests"])
        self.assertEqual(stats["capture_errors"], 0)
        by_text = sorted(json.dumps({k: v for k, v in r.items() if k != "metadata"}, sort_keys=True) for r in self.server.seen)
        self.assertEqual(sorted(json.dumps(r["request"], sort_keys=True) for r in records), by_text)      # what the model got, field for field
        raw = gzip.open(path, "rt").read()
        for private in (KEY, "device_id", "user_id", str(Path.home()), Path.home().name + "@"):
            self.assertNotIn(private, raw)
        self.assertTrue(all(r["status"] == 200 and "message_stop" in r["reply"] or r["reply"].startswith("{") for r in records))

    def test_a_draft_is_captured_whole(self):
        args = argparse.Namespace(temperature=0.2, reply_cap=1000, limit=180, guide=None, max_rounds=1)
        result = run.one_run(self.tmp / "r1", "standin", TOOLS["claude"], 31, self.url, KEY, args)
        self.judge(self.tmp / "r1" / capture.NAME, result["rounds"][0])

    def test_a_repair_is_captured_whole(self):
        (self.tmp / "tree").mkdir()
        (self.tmp / "tree/deploy.yml").write_text("- hosts: all\n")
        repairer = autorepair.make_model_repairer("standin", self.url, KEY, {"temperature": 0.7, "max_tokens": 1000}, 180, "http://127.0.0.1:1/mcp", None, 31)
        _, info = repairer(self.tmp, self.tmp / "tree", "feedback", "history", None)
        self.judge(self.tmp / "session" / capture.NAME, info)


if __name__ == "__main__":
    unittest.main()
