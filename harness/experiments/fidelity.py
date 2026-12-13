import glob, json, pickle, sys, subprocess
from replay import *
srv = json.loads((RUNS / "server.json").read_text())
secret = subprocess.run(["ssh", srv["ssh"], "cat /etc/llamacpp/api-key"], capture_output=True, text=True, check=True).stdout.strip()
base = claude_request()
pickle.dump((srv, base), open("claude-req.pkl", "wb"))
paths = glob.glob(str(RUNS / "runs/qwen4-35b-a3b-q8-upstream__qwen4-nothink*/claude/task-*/r*/home/.claude/projects/-work/*.jsonl"))
loops = []
for p in sorted(paths):
    msgs = transcript(p)
    try:
        top, count, ctx = cut_points(msgs, 1)
    except IndexError:
        continue
    if count >= 20:
        loops.append(p)
        print(len(loops) - 1, p.split("runs/")[1].split("/home")[0], count, top[:90])
pickle.dump(loops, open("loops.pkl", "wb"))
# fidelity: the same cut conversation on both routes should be about the same number of prompt tokens
for p in loops[:3]:
    _, _, ctx = cut_points(transcript(p), 1)
    a = post(srv["url"].rstrip("/"), secret, "/v1/messages", {"model": MODEL, "max_tokens": 1, "system": base["system"], "tools": base["tools"],
             "messages": ctx, "chat_template_kwargs": {"enable_thinking": False}})["usage"]
    b = post(srv["url"].rstrip("/"), secret, "/v1/chat/completions", {"model": MODEL, "max_tokens": 1, "messages": to_openai(base["system"], ctx),
             "tools": [{"type": "function", "function": {"name": t["name"], "description": t.get("description", ""), "parameters": t["input_schema"]}} for t in base["tools"]],
             "chat_template_kwargs": {"enable_thinking": False}})["usage"]
    print("prompt tokens messages route", a.get("input_tokens", 0) + a.get("cache_read_input_tokens", 0), "chat route", b["prompt_tokens"])
