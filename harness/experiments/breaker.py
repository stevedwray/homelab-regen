"""Run after fidelity setup: needs claude-req.pkl and loops.pkl (see replay.py) in the current directory."""
import json, pickle, subprocess, time
from replay import *
srv, base = pickle.load(open("claude-req.pkl", "rb"))
loops = pickle.load(open("loops.pkl", "rb"))
secret = subprocess.run(["ssh", srv["ssh"], "cat /etc/llamacpp/api-key"], capture_output=True, text=True, check=True).stdout.strip()
tools = [{"type": "function", "function": {"name": t["name"], "description": t.get("description", ""), "parameters": t["input_schema"]}} for t in base["tools"]]
MSG = ("Blocked: you have already run this exact command several times and the result is the same every time. "
       "Do not run it again. Use what you already have and do the next step of the task.")
out = open(RUNS / "loop-breaker.jsonl", "a")
for i, p in enumerate(loops):
    for keep in (3, 6):
        top, count, ctx = cut_points(transcript(p), keep)
        messages = to_openai(base["system"], ctx)
        last = max(n for n, m in enumerate(messages) if m["role"] == "tool")
        messages[last]["content"] = MSG          # what a hook refusing this call would put there
        body = {"model": MODEL, "max_tokens": 2000, "messages": messages, "tools": tools, **BASE}
        for n in range(8):
            r = post(srv["url"].rstrip("/"), secret, "/v1/chat/completions", body)
            m = r["choices"][0]["message"]
            calls = [key(t["function"]["name"], json.loads(t["function"]["arguments"])) for t in m.get("tool_calls") or []]
            out.write(json.dumps({"loop": i, "keep": keep, "n": n, "repeat": top in calls, "top": top[:600],
                                  "first": (calls[0] if calls else m.get("content") or "")[:600]}) + "\n"); out.flush()
        print(time.strftime("%H:%M"), "done", i, keep, flush=True)
