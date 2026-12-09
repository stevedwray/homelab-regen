"""A stand-in model server with fixed replies, for dry runs: it writes output/task-NN/GAPS.md the way each tool expects."""
import http.server
import json
import re
import threading


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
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
