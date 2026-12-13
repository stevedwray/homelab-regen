#!/usr/bin/env python3
"""Claude Code PreToolUse hook: refuse a tool call that has already run several times with no new file change.

Local models can get stuck repeating one command until the time limit, and sampling settings do not get them out
(docs/model-testing.md). Exit code 2 blocks the call and gives the model the text on stderr.
"""
import json
import sys
from pathlib import Path

ALLOWED = 3          # identical calls let through before the next one is refused
MESSAGE = ("Blocked: you have already run this exact command several times and the result is the same every time. "
           "Do not run it again. Use what you already have and do the next step of the task.")


def main() -> int:
    call = json.load(sys.stdin)
    given = dict(call.get("tool_input") or {})
    given.pop("description", None)          # different wording does not make it a different call
    key = call.get("tool_name", "") + json.dumps(given, sort_keys=True)
    path = Path(__file__).with_name("loop-guard.json")
    state = json.loads(path.read_text()) if path.is_file() else {"counts": {}, "blocked": 0}
    if call.get("tool_name") in ("Write", "Edit") and key not in state["counts"]:
        state["counts"] = {}                # a new file change: running the same check again is reasonable
    state["counts"][key] = state["counts"].get(key, 0) + 1
    refuse = state["counts"][key] > ALLOWED
    state["blocked"] += refuse
    path.write_text(json.dumps(state))
    if refuse:
        print(MESSAGE, file=sys.stderr)
    return 2 if refuse else 0


if __name__ == "__main__":
    sys.exit(main())
