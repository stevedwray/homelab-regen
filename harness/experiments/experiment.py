"""Run after fidelity setup: needs claude-req.pkl and loops.pkl (see replay.py) in the current directory."""
import json, pickle, subprocess, time
from replay import *
srv, base = pickle.load(open("claude-req.pkl", "rb"))
loops = pickle.load(open("loops.pkl", "rb"))
secret = subprocess.run(["ssh", srv["ssh"], "cat /etc/llamacpp/api-key"], capture_output=True, text=True, check=True).stdout.strip()
tools = [{"type": "function", "function": {"name": t["name"], "description": t.get("description", ""), "parameters": t["input_schema"]}} for t in base["tools"]]
out = open(RUNS / "loop-replay.jsonl", "a")
for i, p in enumerate(loops):
    for point, keep in (("entry", 1), ("stuck", 6)):
        top, count, ctx = cut_points(transcript(p), keep)
        for name, extra in CONFIGS.items():
            body = {"model": MODEL, "max_tokens": 6000 if name == "thinking" else 2000, "messages": to_openai(base["system"], ctx),
                    "tools": tools, **BASE, **extra}
            for n in range(8):
                row = {"loop": i, "point": point, "config": name, "n": n}
                try:
                    r = post(srv["url"].rstrip("/"), secret, "/v1/chat/completions", body)
                    c = r["choices"][0]
                    calls = []
                    for t in c["message"].get("tool_calls") or []:
                        try:
                            calls.append(key(t["function"]["name"], json.loads(t["function"]["arguments"])))
                        except ValueError:
                            calls.append("unparseable")
                    row.update(repeat=top in calls, ncalls=len(calls), finish=c["finish_reason"],
                               first=(calls[0] if calls else c["message"].get("content") or "")[:200],
                               tokens=r["usage"]["completion_tokens"])
                except Exception as e:
                    row["error"] = str(e)[:200]
                out.write(json.dumps(row) + "\n"); out.flush()
        print(time.strftime("%H:%M"), "done", i, point, flush=True)
