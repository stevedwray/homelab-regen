"""A stand-in model server with fixed replies, for dry runs: it writes output/task-NN/GAPS.md the way each tool expects."""
import http.server
import json
import re
import threading


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def messages(self, request):
        """The Anthropic-style route, as Claude Code uses it: one Write call, then "done"."""
        self.server.seen.append(request)
        messages = request["messages"]
        task = re.search(r"output/task-(\d\d)", json.dumps(messages))
        path = f"/work/output/task-{task.group(1) if task else '01'}/GAPS.md"
        tools = {t["name"] for t in request.get("tools") or []}
        # one Write per prompt: done once an assistant tool call follows the last real user prompt (Claude Code
        # answers an unreadable-file Write with an error and a placeholder "(no content)" turn)
        def prompt(m):
            return m["role"] == "user" and isinstance(m["content"], list) and any(
                b.get("type") == "text" and b["text"] != "(no content)" for b in m["content"]) and not any(
                b.get("type") == "tool_result" for b in m["content"])
        start = max(i for i, m in enumerate(messages) if prompt(m) or (m["role"] == "user" and isinstance(m["content"], str)))
        answered = any(m["role"] == "assistant" for m in messages[start:])
        call = "Write" in tools and not answered
        script = getattr(self.server, "script", None)      # tool calls a test wants made before the usual Write
        if script and script[0]["name"] in tools:
            return self.reply(request, {"type": "tool_use", "id": f"toolu_s{len(script)}", **script.pop(0)})
        if getattr(self.server, "repeat", False) and "Bash" in tools:
            return self.reply(request, None if (self.server.repeat != "ignore" and "Blocked:" in json.dumps(messages)) or len(self.server.seen) > 30 else
                              {"type": "tool_use", "id": f"toolu_r{len(self.server.seen)}", "name": "Bash", "input": {"command": "echo again"}})
        block = ({"type": "tool_use", "id": "toolu_1", "name": "Write", "input": {"file_path": path, "content": "stand-in\n"}}
                 if call else {"type": "text", "text": "done"})
        return self.reply(request, block if call else None)

    def reply(self, request, tool_use):
        call = tool_use is not None
        block = tool_use or {"type": "text", "text": "done"}
        stop = "tool_use" if call else "end_turn"
        usage = {"input_tokens": 10, "output_tokens": 5}
        base = {"id": "msg_1", "type": "message", "role": "assistant", "model": request["model"]}
        self.send_response(200)
        if request.get("stream"):
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            start = {"type": "content_block_start", "index": 0,
                     "content_block": {**block, "input": {}} if call else {"type": "text", "text": ""}}
            delta = ({"type": "input_json_delta", "partial_json": json.dumps(block["input"])} if call
                     else {"type": "text_delta", "text": "done"})
            thinks = (request.get("thinking") or {}).get("type") == "enabled" and getattr(self.server, "thinks", False)
            thought = [("content_block_start", {"type": "content_block_start", "index": 0, "content_block": {"type": "thinking", "thinking": "", "signature": ""}}),
                       ("content_block_delta", {"type": "content_block_delta", "index": 0, "delta": {"type": "thinking_delta", "thinking": "marker-thought"}}),
                       ("content_block_delta", {"type": "content_block_delta", "index": 0, "delta": {"type": "signature_delta", "signature": "x"}}),
                       ("content_block_stop", {"type": "content_block_stop", "index": 0})] if thinks else []
            at = 1 if thinks else 0
            for name, data in (
                    ("message_start", {"type": "message_start", "message": {**base, "content": [], "stop_reason": None,
                                                                            "usage": {"input_tokens": 10, "output_tokens": 0}}}),
                    *thought,
                    ("content_block_start", {**start, "index": at}),
                    ("content_block_delta", {"type": "content_block_delta", "index": at, "delta": delta}),
                    ("content_block_stop", {"type": "content_block_stop", "index": at}),
                    ("message_delta", {"type": "message_delta", "delta": {"stop_reason": stop, "stop_sequence": None},
                                       "usage": {"output_tokens": 5}}),
                    ("message_stop", {"type": "message_stop"})):
                self.wfile.write(f"event: {name}\ndata: {json.dumps(data)}\n\n".encode())
        else:
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({**base, "content": [block], "stop_reason": stop, "usage": usage}).encode())

    def do_POST(self):
        request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path.startswith("/v1/messages"):
            return self.messages(request)
        self.server.seen.append(request)
        messages = request["messages"]
        task = re.search(r"output/task-(\d\d)", json.dumps(messages))
        path = f"output/task-{task.group(1) if task else '01'}/GAPS.md"
        tools = {t["function"]["name"]: t["function"] for t in request.get("tools") or []}
        call = None
        if "write" in tools and messages[-1]["role"] != "tool":
            wanted = tools["write"]["parameters"]["properties"]
            where = next(k for k in wanted if "path" in k.lower())
            where_value = f"/work/{path}" if where == "filePath" else path
            call = {"index": 0, "id": "call_1", "type": "function",
                    "function": {"name": "write", "arguments": json.dumps({where: where_value, "content": "stand-in\n"})}}
        # Aider names the fence it will accept; it is longer when a file it was given contains ```
        fence = "````" if "````" in str(messages[0].get("content")) else "```"
        text = "" if call else ("done" if tools else f"{path}\n{fence}\nstand-in\n{fence}\n")
        delta = {"role": "assistant", "content": text, **({"tool_calls": [call]} if call else {})}
        finish = "tool_calls" if call else "stop"
        usage = {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}
        base = {"id": "x", "created": 0, "model": request["model"]}
        self.send_response(200)
        if request.get("stream"):
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            chunk = {**base, "object": "chat.completion.chunk"}
            for part in ({**chunk, "choices": [{"index": 0, "delta": delta, "finish_reason": None}]},
                         {**chunk, "choices": [{"index": 0, "delta": {}, "finish_reason": finish}]},
                         {**chunk, "choices": [], "usage": usage}):
                self.wfile.write(f"data: {json.dumps(part)}\n\n".encode())
            self.wfile.write(b"data: [DONE]\n\n")
        else:
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({**base, "object": "chat.completion", "usage": usage, "choices": [
                {"index": 0, "message": delta, "finish_reason": finish}]}).encode())


def start() -> http.server.ThreadingHTTPServer:
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.seen = []
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server
