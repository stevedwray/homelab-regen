#!/usr/bin/env python3
"""Claude Code hook that gets a stuck local model out of a loop.

Two kinds were seen (docs/model-testing.md): one command repeated exactly, and hundreds of slightly different probes
with nothing written. A refusal alone does not always work (one run ignored it 560 times), so after a warning the
hook ends the turn. Register it for PreToolUse and UserPromptSubmit; a new prompt starts the counts again.
"""
import fcntl
import hashlib
import json
import os
import sys
from pathlib import Path

ALLOWED = 3          # identical calls let through before the next one is refused
REFUSALS = 3         # refused repeats before the turn is ended
WARN, STOP = 45, 70  # calls with no change to the output folder; successful runs mostly stayed under 40
RESEARCH = "mcp__vendor-docs__"   # documentation lookups: not counted as work without output, limited on their own
RESEARCH_LIMIT = 60               # lookups in one turn; the 12 runs that used the library made 8 to 43

REPEATED = ("Blocked: you have already run this exact command several times and the result is the same every time. "
            "Do not run it again. Use what you already have and do the next step of the task.")
STALLED = (f"Blocked: {WARN} tool calls have passed without any change to the files in output/. Stop investigating. "
           "Write what you have now, and record anything you are unsure of in GAPS.md.")
ENOUGH = (f"Blocked: {RESEARCH_LIMIT} documentation lookups have been made in this turn. Stop researching. Write the output "
          "with what you have found, and record anything still unknown in GAPS.md.")
ENDED = "The loop guard ended this turn: the same work was being repeated with no progress."


def output_signature():
    """A hash of the output folder's contents, or None where there is no such folder (the stall rule is then off)."""
    folder = Path(os.environ.get("CLAUDE_PROJECT_DIR") or ".") / "output"
    if not folder.is_dir():
        return None
    digest = hashlib.sha256()
    for path in sorted(folder.rglob("*")):
        if path.is_file() and not path.is_symlink():
            digest.update(f"{path.relative_to(folder)}\0".encode() + hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def end_turn(state: dict):
    state["stops"] += 1
    print(json.dumps({"continue": False, "stopReason": ENDED, "hookSpecificOutput": {
        "hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": ENDED}}))


def load(path: Path) -> dict:
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):                # none yet, or damaged: count again rather than fail every call
        return {"blocked": 0, "stops": 0}


def main() -> int:
    call = json.load(sys.stdin)
    path = Path(__file__).with_name("loop-guard.json")
    with path.with_suffix(".lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)         # tool calls made together run this hook at the same time
        return judge(call, path)


def judge(call: dict, path: Path) -> int:
    state = load(path)
    fresh = {"counts": {}, "since": 0, "refusals": 0, "signature": output_signature()}
    fresh["research"] = 0
    if call.get("hook_event_name") == "UserPromptSubmit" or "counts" not in state:
        state.update(fresh)
        if call.get("hook_event_name") == "UserPromptSubmit":
            path.write_text(json.dumps(state))
            return 0
    elif fresh["signature"] != state["signature"]:
        state.update(fresh)                      # the output changed: that is progress

    given = dict(call.get("tool_input") or {})
    given.pop("description", None)               # different wording does not make it a different call
    key = call.get("tool_name", "") + json.dumps(given, sort_keys=True)
    if call.get("tool_name") in ("Write", "Edit") and key not in state["counts"]:
        state["counts"] = {}                     # a new file change: running the same check again is reasonable
    state["counts"][key] = state["counts"].get(key, 0) + 1
    research = str(call.get("tool_name", "")).startswith(RESEARCH)
    if research:                                 # looking things up is not a stall; it has its own limit
        state["research"] = state.get("research", 0) + 1
    else:
        state["since"] += 1
    stalled = state["signature"] is not None

    code = 0
    if state["counts"][key] > ALLOWED:
        state["blocked"] += 1
        state["refusals"] += 1
        if state["refusals"] >= REFUSALS:
            end_turn(state)
        else:
            print(REPEATED, file=sys.stderr)
            code = 2
    elif research and state["research"] > RESEARCH_LIMIT:
        state["blocked"] += 1
        state["refusals"] += 1
        if state["refusals"] >= REFUSALS:
            end_turn(state)
        else:
            print(ENOUGH, file=sys.stderr)
            code = 2
    elif research:
        pass
    elif stalled and state["since"] >= STOP:
        end_turn(state)
    elif stalled and state["since"] == WARN:
        state["blocked"] += 1
        print(STALLED, file=sys.stderr)
        code = 2
    path.write_text(json.dumps(state))
    return code


if __name__ == "__main__":
    sys.exit(main())
