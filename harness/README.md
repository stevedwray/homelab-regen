# Test runner

Runs a command-line coding tool with a local model on a spec task, in a sandbox, then checks the output. The plan is
[docs/model-testing.md](../docs/model-testing.md). **Not for builders.**

## Setup, once

Needs `bwrap`, `swipl`, and the tools (`opencode`, `aider`, `claude`). The model server is llama.cpp behind llama-swap.
Its address is kept outside the repository, in `~/homelab-model-tests/server.json`:

```json
{"url": "http://<model host>:<model port>", "ssh": "<ssh name of the model host>"}
```

## Run

```bash
python3 -m unittest discover -s harness        # sandbox and dry run; uses no real model
python3 harness/run.py --models <llama-swap id> <llama-swap id> --tools opencode aider claude --tasks 1 7 12
```

- Results: `~/homelab-model-tests/summary.md`; each run's folder under `runs/` holds the workspace, tool logs and check reports.
- Stop and start at any time. Finished runs are skipped; an interrupted one is set aside and redone.
- A run recorded as `error` or `timeout` stays; `--retry-failed` redoes it.
- It will not replace a loaded model that is not in `--models` unless given `--unload-others`.

## Checks beside check.py

Recorded per round and shown in `summary.md`; never given to the builder, so the fix round stays comparable.

| | |
|---|---|
| `misplaced` | task keywords written as module arguments, `role:` inside `tasks:` |
| `invented_env` | the output reads an environment variable that neither the packet nor the spec has |
| `syntax` | `ansible-playbook --syntax-check`; needs `--target <target repository>` or `"target"` in `server.json` |

`summary.md` starts with the first attempt (no fix round), per task. For runs made before these checks existed:
`python3 harness/rescore.py --target <target repository>` writes `rescore.md` from the final files and changes no run.

## What the sandbox allows

| | |
|---|---|
| Read and write | The run's workspace and a throw-away home |
| Read only | `/usr`, certificates, the tool itself, the workspace's `.git` |
| Network | None. A Unix socket to `proxy.py`, which forwards chat requests, adds the key and fixes temperature and reply cap |

Before the check, links and nested `.git` folders are removed from the workspace and listed in the result.

## Known-good outputs

`harness/baseline/` holds one output that passes the checker for tasks 1, 7 and 12; `python3 harness/baseline.py` checks
them, with a syntax check against `TARGET_REPOSITORY` (default `~/git/proxmox-homelab`) when it is there. They are
fixtures for the checker, not proven deployments: nothing has run them. They are an answer key and must stay out of any
builder's folder.

## Limits

- The tools run differently: OpenCode is an agent and may run commands inside the sandbox; Aider gets `PACKET.md` and
  edits files (`whole` edit format).
- `check.py` is run without `--target`, so the Ansible syntax check is reported as not run.
- Aider cannot make a file executable, so "smoke test is not executable" counts against the tool, not the model.
- Claude Code (`--tools claude`) uses the Anthropic-style messages route; only a short real run has been done so far.
