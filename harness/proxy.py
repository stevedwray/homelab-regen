"""Host side of the sandbox's only way out: a Unix socket that forwards chat requests to the model server.

It adds the API key (which therefore never enters the sandbox), sets the same temperature and reply cap for every
run, and counts requests, tokens, cap hits and errors. A run given a documentation library also gets /mcp, answered
here by docsproxy.py.

With `capture`, every model request and its raw reply are appended to that file (capture.py: what is kept and what is left out).
"""
import http.client
import http.server
import json
import socketserver
import threading
import time
import urllib.parse

from capture import Capture

# The OpenAI-style chat route (OpenCode, Aider) and the Anthropic-style messages routes (Claude Code).
ALLOWED = {("GET", "/v1/models"), ("POST", "/v1/chat/completions"),
           ("POST", "/v1/messages"), ("POST", "/v1/messages/count_tokens")}


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def address_string(self):
        return "sandbox"

    def do_GET(self):
        if self.path == "/mcp" and self.server.docs:
            self.send_error(405)             # no server-to-client stream
            return
        self.forward()

    def do_POST(self):
        if self.path == "/mcp" and self.server.docs:
            self.mcp()
            return
        self.forward()

    def mcp(self):
        try:
            reply = self.server.docs.handle(json.loads(self.body()))
        except (ValueError, TypeError, AttributeError):
            self.send_error(400)
            return
        data = b"" if reply is None else json.dumps(reply).encode()
        self.send_response(202 if reply is None else 200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(data)
        self.close_connection = True

    def body(self) -> bytes:
        if self.headers.get("Transfer-Encoding", "").lower() != "chunked":
            return self.rfile.read(int(self.headers.get("Content-Length") or 0))
        data = b""
        while size := int(self.rfile.readline().split(b";")[0], 16):
            data += self.rfile.read(size)
            self.rfile.readline()
        self.rfile.readline()
        return data

    def forward(self):
        server = self.server
        body = self.body()
        if (self.command, self.path.split("?")[0]) not in ALLOWED:
            server.count(refused=1)
            self.send_error(403)
            return
        headers = {"Content-Type": "application/json"}
        if server.key:
            headers["Authorization"] = f"Bearer {server.key}"
        if self.command == "POST":
            try:
                request = json.loads(body)
                request.pop("max_completion_tokens", None)
                if "chat_template_kwargs" in server.fixed or server.strip_reasoning:
                    # The profile decides the reasoning mode; drop the tool's own request for one (Claude Code sends
                    # thinking / effort settings that the server turns into reasoning_effort).
                    for field in ("thinking", "output_config", "reasoning_effort", "reasoning"):
                        request.pop(field, None)
                request.update(server.fixed)
                if request.get("stream") and self.path.startswith("/v1/chat/"):
                    request["stream_options"] = {"include_usage": True}
            except (ValueError, TypeError, AttributeError):
                self.send_error(400)
                return
            body = json.dumps(request).encode()
            if not self.path.startswith("/v1/messages/count_tokens"):
                server.count(requests=1)
        url = urllib.parse.urlsplit(server.upstream)
        connection = http.client.HTTPConnection(url.hostname, url.port, timeout=server.timeout_s)
        started, status, seen, failed, began = False, None, b"", None, time.time()
        try:
            connection.request(self.command, self.path, body or None, headers)
            reply = connection.getresponse()
            status = reply.status
            if reply.status >= 400:
                server.count(errors=1)
            self.send_response(reply.status)
            self.send_header("Content-Type", reply.getheader("Content-Type", "application/json"))
            self.send_header("Connection", "close")
            self.end_headers()
            started = True
            while chunk := reply.read1(65536):
                seen += chunk
                self.wfile.write(chunk)
                self.wfile.flush()
            if self.command == "POST" and not self.path.startswith("/v1/messages/count_tokens"):
                server.account(seen.decode(errors="replace"))
        except (OSError, http.client.HTTPException) as error:
            failed = type(error).__name__
            server.count(errors=1)
            if not started:
                try:
                    self.send_error(502)
                except OSError:
                    pass
        finally:
            connection.close()
            self.close_connection = True
            if server.capture and self.command == "POST" and not self.path.startswith("/v1/messages/count_tokens"):
                if why := server.capture.write(self.path, request, status, seen, failed, began):
                    server.count(capture_errors=1)
                    print(f"capture failed: {why}", flush=True)


class Proxy(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = True

    def __init__(self, socket_path: str, upstream: str, key: str, fixed: dict, timeout_s: int = 3600, docs=None, capture=None):
        super().__init__(socket_path, Handler)
        self.docs = docs
        self.capture = Capture(capture, key) if capture else None
        # "strip_reasoning" is not a request field: it makes the proxy drop the tool's own reasoning settings for servers
        # (Gufo) whose messages route takes no chat_template_kwargs, where the server's launch defaults pick the mode.
        fixed = dict(fixed)
        self.strip_reasoning = fixed.pop("strip_reasoning", False)
        self.upstream, self.key, self.fixed, self.timeout_s = upstream, key, fixed, timeout_s
        self.stats = dict(requests=0, errors=0, refused=0, prompt_tokens=0, completion_tokens=0, cap_hits=0, capture_errors=0)
        self.lock = threading.Lock()

    def count(self, **amounts):
        with self.lock:
            for name, amount in amounts.items():
                self.stats[name] += amount

    def account(self, text: str):
        """Usage and finish reason, from a plain JSON reply or a stream of `data:` lines."""
        parts = [line[5:].strip() for line in text.splitlines() if line.startswith("data:")] or [text]
        for part in parts:
            try:
                data = json.loads(part)
            except ValueError:
                continue
            if not isinstance(data, dict):
                continue
            # Anthropic-style: usage inside message_start / message_delta events, or at the top of a plain reply
            message = data.get("message") if isinstance(data.get("message"), dict) else {}
            usage = data.get("usage") or message.get("usage") or {}
            stop = (data.get("delta") or {}).get("stop_reason") if data.get("type") == "message_delta" else data.get("stop_reason")
            self.count(prompt_tokens=usage.get("prompt_tokens") or usage.get("input_tokens") or 0,
                       completion_tokens=usage.get("completion_tokens") or usage.get("output_tokens") or 0,
                       cap_hits=sum(c.get("finish_reason") == "length" for c in data.get("choices") or [])
                       + (stop == "max_tokens"))

    def start(self):
        threading.Thread(target=self.serve_forever, daemon=True).start()
        return self
