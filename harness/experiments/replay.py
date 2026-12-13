"""Replay a looping Claude Code conversation on the chat route and count how often the next step repeats itself."""
import argparse, collections, glob, json, sys, tempfile, urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "harness"))
import run, standin, profiles  # noqa: E402
from tools import TOOLS  # noqa: E402

RUNS = Path.home() / "homelab-model-tests"
MODEL = "qwen4-35b-a3b-q8-upstream"


def claude_request():
    """The system prompt and tool list Claude Code sends, captured from a stand-in run."""
    server = standin.start()
    tmp = tempfile.mkdtemp()
    args = argparse.Namespace(temperature=0.2, reply_cap=1000, limit=180, guide=REPO / "harness/guides/builder.md")
    run.one_run(Path(tmp) / "r1", "standin", TOOLS["claude"], 12, f"http://127.0.0.1:{server.server_port}", "k", args)
    server.shutdown()
    return server.seen[0]


def text_of(content):
    if isinstance(content, str):
        return content
    return "\n".join(b.get("text", "") for b in content if b.get("type") == "text")


def transcript(path):
    """Anthropic-style messages from a session log; blocks of one reply are merged."""
    out, last_id = [], None
    for line in open(path):
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        msg = entry.get("message")
        if entry.get("type") not in ("user", "assistant", "system") or not isinstance(msg, dict):
            continue
        content = msg.get("content")
        if isinstance(content, str):
            content = [{"type": "text", "text": content}]
        if msg["role"] == "assistant" and out and out[-1]["role"] == "assistant" and msg.get("id") == last_id:
            out[-1]["content"] += content
        else:
            out.append({"role": msg["role"], "content": list(content)})
        last_id = msg.get("id")
    return out


def to_openai(system, messages):
    out = [{"role": "system", "content": text_of(system)}]
    for m in messages:
        if m["role"] == "assistant":
            calls = [{"id": b["id"], "type": "function", "function": {"name": b["name"], "arguments": json.dumps(b["input"])}}
                     for b in m["content"] if b.get("type") == "tool_use"]
            entry = {"role": "assistant", "content": text_of(m["content"])}
            if calls:
                entry["tool_calls"] = calls
            out.append(entry)
            continue
        for b in m["content"]:
            if b.get("type") == "tool_result":
                out.append({"role": "tool", "tool_call_id": b["tool_use_id"], "content": text_of(b.get("content") or "")})
        if text_of(m["content"]):
            out.append({"role": m["role"], "content": text_of(m["content"])})
    return out


def key(name, args):
    args = dict(args)
    args.pop("description", None)     # wording of the description does not make it a different command
    return name + json.dumps(args, sort_keys=True)


def cut_points(messages, keep):
    """The most repeated call, and the conversation up to just before its (keep+1)th time."""
    calls = [(i, key(b["name"], b["input"])) for i, m in enumerate(messages) if m["role"] == "assistant"
             for b in m["content"] if b.get("type") == "tool_use"]
    top, count = collections.Counter(k for _, k in calls).most_common(1)[0]
    where = [i for i, k in calls if k == top]
    return top, count, messages[:where[keep]] if len(where) > keep else None


def post(server, secret, path, body):
    req = urllib.request.Request(server + path, json.dumps(body).encode(),
                                 {"Content-Type": "application/json", "Authorization": f"Bearer {secret}"})
    with urllib.request.urlopen(req, timeout=900) as reply:
        return json.load(reply)


BASE = {"temperature": 0.7, "top_p": 0.8, "top_k": 20, "min_p": 0.05, "presence_penalty": 0.0,
        "chat_template_kwargs": {"enable_thinking": False}}
CONFIGS = {
    "as-run": {},
    "intended": {"min_p": 0.0, "presence_penalty": 1.5},
    "intended-wide": {"min_p": 0.0, "presence_penalty": 1.5, "repeat_last_n": 4096},
    "dry": {"dry_multiplier": 0.8, "dry_base": 1.75, "dry_allowed_length": 20, "dry_penalty_last_n": 8192},
    "thinking": {"chat_template_kwargs": {"enable_thinking": True}},
}
