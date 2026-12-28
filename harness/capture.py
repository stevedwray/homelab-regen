"""Keeps what the model was sent and what it answered, one JSON line per request in a gzip file, for reading failures afterwards.

Kept: the request exactly as it went to the model server (after the harness's own changes) and the raw reply, with status and times.
Left out, always: request and reply headers (so the API key), and the request's `metadata`, where Claude Code puts a device, account and session
id. As a second line, anything that looks like a credential is replaced by a marker and counted in `redactions`: the server key itself, bearer
tokens, `sk-` keys, private key blocks and e-mail
addresses (except `noreply@`, which stands in Claude Code's own instructions). The file is readable by its owner only. The model never sees it, and it stays with the
run's records outside the repository.

    python3 harness/capture.py FILE            one line per request, and what a search for sensitive text finds
"""
import gzip
import json
import os
import re
import sys
import threading
import time
from pathlib import Path

NAME = "requests.jsonl.gz"
SENSITIVE = [("private_key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(-----END [A-Z ]*PRIVATE KEY-----|$)", re.S)),
             ("bearer", re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/-]{16,}=*")),
             ("api_key", re.compile(r"\bsk-[A-Za-z0-9_-]{16,}")),
             ("email", re.compile(r"\b(?!noreply@)[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}\b"))]


class Capture:
    def __init__(self, path: Path, key: str = ""):
        self.path, self.lock, self.number = Path(path), threading.Lock(), 0
        self.key = key if key and len(key) >= 8 else None       # "none" is what an unprotected server is given
        os.close(os.open(self.path, os.O_CREAT | os.O_APPEND | os.O_WRONLY, 0o600))

    def clean(self, text: str, found: dict) -> str:
        if self.key and self.key in text:
            found["server_key"] = found.get("server_key", 0) + text.count(self.key)
            text = text.replace(self.key, "<removed: server_key>")
        for name, pattern in SENSITIVE:
            text, n = pattern.subn(f"<removed: {name}>", text)
            if n:
                found[name] = found.get(name, 0) + n
        return text

    def walk(self, value, found: dict):
        if isinstance(value, str):
            return self.clean(value, found)
        if isinstance(value, list):
            return [self.walk(v, found) for v in value]
        if isinstance(value, dict):
            return {k: self.walk(v, found) for k, v in value.items()}
        return value

    def write(self, path: str, request: dict, status: int | None, reply: bytes, failed: str | None, began: float) -> str | None:
        """Appends one record. Returns why it could not, or None: a capture that fails must not end the model's session."""
        try:
            found: dict = {}
            kept = self.walk({k: v for k, v in request.items() if k != "metadata"}, found)
            raw = self.clean(reply.decode(errors="replace"), found)
            with self.lock:
                self.number += 1
                record = {"n": self.number, "began": round(began, 3), "seconds": round(time.time() - began, 3), "path": path.split("?")[0], "status": status,
                          "failed": failed, "metadata_left_out": "metadata" in request, "redactions": found, "request": kept, "reply": raw}
                with gzip.open(self.path, "at", compresslevel=6) as out:
                    out.write(json.dumps(record) + "\n")
        except Exception as error:      # noqa: BLE001 - see above; the caller counts it
            return f"{type(error).__name__}: {str(error)[:200]}"
        return None


def read(path: Path) -> list[dict]:
    with gzip.open(path, "rt") as f:
        return [json.loads(line) for line in f]


def thinking(records: list[dict]) -> dict:
    """How many model replies there are, how many hold thinking text, and how many requests hand earlier thinking back."""
    replies = [r for r in records if r["path"] == "/v1/messages" and r["status"] == 200]
    thought = sum(any(json.loads(d).get("delta", {}).get("thinking") for d in re.findall(r"^data: (\{.*thinking_delta.*\})\s*$", r["reply"], re.M)) for r in replies)
    back = sum(any(isinstance(m.get("content"), list) and any(b.get("type") == "thinking" for b in m["content"]) for m in r["request"].get("messages") or []) for r in replies)
    return {"replies": len(replies), "with_thinking": thought, "handed_back": back}


def main() -> int:
    bad = 0
    for r in read(Path(sys.argv[1])):
        text = json.dumps(r)
        left = [name for name, pattern in SENSITIVE if pattern.search(text)] + (["metadata"] if "metadata" in r["request"] else [])
        bad += bool(left)
        print(f"{r['n']:4} {r['status']} {r['seconds']:8.1f}s messages {len(r['request'].get('messages') or []):3} reply {len(r['reply']):7} bytes"
              f" redactions {r['redactions'] or 'none'} still there: {left or 'nothing'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
