"""The builder sees vendor documentation and nothing else, and every call is recorded.

python3 -m unittest discover -s harness
"""
import argparse
import http.server
import json
import shutil
import tempfile
import threading
import unittest
from pathlib import Path

import docsproxy
import run
import standin
from tools import TOOLS

PAGE = {"file_path": "vendor/authentik/ldap.md", "heading_path": "LDAP", "component": "authentik",
        "version": "2026.8.5", "chunk_text": "Create an LDAP provider.", "score": 0.9}
LAB = {"file_path": "docs/lab-secret.md", "chunk_text": "this lab does it like so", "score": 0.99}


class Fake:
    """The server's side: the vendor tools and one tool the builder must not get."""

    def __init__(self, offered=("search_vendor_docs", "list_components", "get_document", "search_docs"), found=(PAGE,)):
        self.offered, self.found, self.asked = offered, found, []

    def request(self, method, params=None):
        if method == "tools/list":
            return {"tools": [{"name": n} for n in self.offered]}
        self.asked.append((params["name"], params["arguments"]))
        if params["name"] == "search_vendor_docs":
            return {"content": [{"type": "text", "text": json.dumps(o)} for o in self.found]}
        return {"content": [{"type": "text", "text": "page text"}]}


def ask(docs, name, arguments):
    return docs.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                        "params": {"name": name, "arguments": arguments}})["result"]


class Missing(unittest.TestCase):
    """A page that does not exist: the builder is told which pages do (a prototype, off unless asked for)."""

    class Server(Fake):
        def request(self, method, params=None):
            if params and params["name"] == "get_document":
                self.asked.append((params["name"], params["arguments"]))
                return {"content": [{"type": "text", "text": "ERROR: no such file in the vendor corpus: 'x'"}], "isError": True}
            return super().request(method, params)

    def run_it(self, suggest):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        docs = docsproxy.VendorDocs(self.Server(found=(PAGE, LAB)), Path(folder.name) / "c.jsonl", suggest=suggest)
        return ask(docs, "get_document", {"file_path": "vendor/authentik/api-reference/flows-execution-flows.md"})

    def test_off_by_default(self):
        self.assertNotIn("Did you mean", self.run_it(False)["content"][0]["text"])

    def test_names_real_vendor_pages_and_nothing_else(self):
        got = self.run_it(True)
        self.assertTrue(got["isError"])
        self.assertIn("Did you mean", got["content"][0]["text"])
        self.assertIn(PAGE["file_path"], got["content"][0]["text"])
        self.assertNotIn(LAB["file_path"], got["content"][0]["text"])


class Restrictions(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.log, self.fake = Path(folder.name) / "calls.jsonl", Fake()
        self.docs = docsproxy.VendorDocs(self.fake, self.log)

    def test_only_three_tools_and_no_wording_about_the_lab_repository(self):
        tools = self.docs.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]
        self.assertEqual([t["name"] for t in tools], ["search_vendor_docs", "list_components", "get_document"])
        self.assertNotIn("search_docs ", json.dumps(tools))
        self.assertNotIn("STACK_CONTRACT", json.dumps(tools))

    def test_other_tools_and_repository_paths_never_reach_the_server(self):
        for name, arguments in (("search_docs", {"query": "x"}), ("list_stacks", {}),
                                ("get_document", {"file_path": "CLAUDE.md"}),
                                ("get_document", {"file_path": "vendor/../CLAUDE.md"}),
                                ("get_document", {"file_path": "/vendor/x.md"}), ("search_vendor_docs", {})):
            self.assertTrue(ask(self.docs, name, arguments)["isError"], (name, arguments))
        self.assertEqual(self.fake.asked, [])
        self.assertTrue(all("refused" in json.loads(line) for line in self.log.read_text().splitlines()))

    def test_arguments_are_limited_and_the_call_is_recorded(self):
        ask(self.docs, "search_vendor_docs", {"query": "ldap", "k": 50, "include_historical": True, "stack": "s"})
        self.assertEqual(self.fake.asked, [("search_vendor_docs", {"query": "ldap", "k": 8})])
        record = json.loads(self.log.read_text())
        self.assertEqual(record["hits"][0]["file_path"], PAGE["file_path"])
        self.assertEqual(record["hits"][0]["version"], "2026.8.5")
        self.assertIn("Create an LDAP provider", record["content"])
        self.assertGreater(record["tokens_estimate"], 0)

    def test_a_result_that_is_not_vendor_documentation_is_dropped(self):
        self.fake.found = (PAGE, LAB)
        text = json.dumps(ask(self.docs, "search_vendor_docs", {"query": "ldap"}))
        self.assertNotIn("this lab does it like so", text)
        self.assertEqual(json.loads(self.log.read_text())["dropped"], 1)

    def test_a_server_that_cannot_serve_a_run_is_reported(self):
        self.assertIsNone(docsproxy.ready(Fake()))
        self.assertIn("search_vendor_docs", docsproxy.ready(Fake(offered=("search_docs", "get_document"))))
        self.assertIn("returns nothing", docsproxy.ready(Fake(found=())))


class McpServer(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        message = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if "id" not in message:
            self.send_response(202)
            self.end_headers()
            return
        result = {} if message["method"] == "initialize" else self.server.fake.request(message["method"], message.get("params"))
        data = f"event: message\ndata: {json.dumps({'jsonrpc': '2.0', 'id': message['id'], 'result': result})}\n\n".encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


@unittest.skipUnless(shutil.which("bwrap") and TOOLS["claude"].binary.is_file(), "bwrap or claude not installed")
class InTheSandbox(unittest.TestCase):
    def test_claude_code_searches_the_library_and_the_arm_settings_reach_the_model(self):
        library = http.server.ThreadingHTTPServer(("127.0.0.1", 0), McpServer)
        library.fake = Fake()
        threading.Thread(target=library.serve_forever, daemon=True).start()
        server = standin.start()
        server.script = [{"name": "mcp__vendor-docs__search_vendor_docs", "input": {"query": "LDAP provider"}}]
        for each in (library, server):
            self.addCleanup(each.server_close)
            self.addCleanup(each.shutdown)
        with tempfile.TemporaryDirectory() as tmp:
            reference, instruction = Path(tmp) / "api.txt", Path(tmp) / "consult.md"
            reference.write_text("POST /api/v3/providers/ldap/ marker-reference\n")
            instruction.write_text("Consult the library. marker-instruction\n")
            (Path(tmp) / "gen").mkdir()
            (Path(tmp) / "gen/network-rules.md").write_text("written by the generator\n")
            args = argparse.Namespace(temperature=0.2, reply_cap=1000, limit=180, guide=None, max_rounds=1,
                                      loop_guard=True, reference=reference, instruction=instruction,
                                      prefill=Path(tmp) / "gen", vendor_docs=f"http://127.0.0.1:{library.server_port}/mcp")
            result = run.one_run(Path(tmp) / "r1", "standin", TOOLS["claude"], 12,
                                 f"http://127.0.0.1:{server.server_port}", "dry-run-key", args)
            logs = (Path(tmp) / "r1/tool-1.log").read_text()[-2000:]
            calls = [json.loads(line) for line in (Path(tmp) / "r1/docs-calls.jsonl").read_text().splitlines()]
            self.assertIn("marker-reference", (Path(tmp) / "r1/ws/PACKET.md").read_text())
            self.assertIn("Files already written for you", (Path(tmp) / "r1/ws/PACKET.md").read_text())
        offered = {t["name"] for r in server.seen for t in r.get("tools") or [] if t["name"].startswith("mcp__")}
        self.assertEqual(offered, {f"mcp__vendor-docs__{t['name']}" for t in docsproxy.TOOLS}, logs)
        self.assertEqual([c["tool"] for c in calls], ["search_vendor_docs"], logs)
        self.assertIn("Create an LDAP provider", str(server.seen[-1]["messages"]))
        self.assertIn("marker-instruction", str(server.seen[0]["messages"]))
        self.assertEqual(result["prefill_report"], {"placed": 1, "unchanged": 1, "modified": [], "deleted": []})
        self.assertEqual(result["stray"], [], logs)
        self.assertEqual(result["status"], "done", logs)


if __name__ == "__main__":
    unittest.main()
