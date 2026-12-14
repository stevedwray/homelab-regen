# Plan: automated testing of local models and coding tools

Status: **stage 1 built** ([harness/](../harness/README.md), dry run and sandbox test pass, 2026-12-09). Stage 0 (known-good
outputs for tasks 1, 7 and 12) is done; see "Stage 0 findings". One real run (Coder-Next, OpenCode, task 12) completed the loop.

**Not for builders.** This document describes how builder output is scored. It must never be in a builder's folder.

## Question to answer

Which local model, under which command-line coding tool, produces the best output from this spec?

## What already exists

- `packet.py <task> --workspace <dir>`: a clean folder with one document (`PACKET.md`), an empty output folder and its own
  git repository.
- `check.py <output> <task> [--target <repo>]`: reads the output, lists `FAIL` and `NOT CHECKED` lines.
- [process.md](process.md): the builder gets the `FAIL` lines once to fix; both results are recorded.

## One run

A run is one (model, tool, task, repeat).

1. Load the model on the model server and confirm it answers. One model at a time; no other model server running there.
2. `packet.py <task> --workspace <results>/<run id>/ws`.
3. Start the tool unattended, sandboxed to that folder, with the prompt `packet.py` prints. Wall-clock limit per run.
4. `check.py` from outside the sandbox. Save the report (first result).
5. Give the tool the `FAIL` lines once, in the same session. Check again (second result).
6. Record: failures before and after, `NOT CHECKED` lines, wall time, tokens in and out, reply-cap hits, `GAPS.md`,
   files written outside the output folder, exit status.

A run that is already recorded is skipped, so the runner can be stopped and restarted. A crashed or timed-out run is
recorded as such, not as a score of zero.

## Isolation

A command-line agent can otherwise read the whole workstation, including a real infrastructure repository and the
checker.

- Sandbox with `bwrap` (installed): read-write on the run's workspace, read-only on the system and the tool itself, a
  throw-away home holding only that tool's configuration.
- Not visible: this repository, any other repository, `~/.ssh`, `~/.config`, real shell history.
- Network: the model server only. Whether `bwrap` alone can enforce that is open (see below).
- The model server's key is read at run time into the tool's environment. It is never written to a file in either
  repository or in the results.
- Nothing the builder writes is executed. `check.py` only reads and syntax-checks.

## Two modes

| Mode | Builder sees | Tests |
|---|---|---|
| Packet (first) | `PACKET.md` only | The model and the tool on equal input |
| Repository (later) | A copy of the spec and docs without `check.py`, `check_roles.py`, tests, this file, git history or `output/` | Whether it queries the Prolog spec well |

A copy, not a git worktree: a worktree carries the history and the checker.

## Models

| Model | Quantisation | Role |
|---|---|---|
| Qwen3-Coder-Next | Q8_0 | First |
| Qwen4-35B-A3B | Q8_0 | First |
| GLM-5.3-Flash | UD-IQ2_XXS (very compressed) | Third; slow |

Left out: Qwen3.8-Flash-Next (in an Aider coding test it hit a 32k reply cap 21 times in 22 exercises).

Basis for the choice (Aider polyglot, 75 exercises, 2026-12-08), pass first try / after one retry: Coder-Next 32% / 61%,
Qwen4-35B 12% / 60%. That test is small coding exercises, not this work.

## Tools

| Tool | Unattended command | Notes |
|---|---|---|
| OpenCode | `opencode run --auto` | First. Agent with an OpenAI-style provider |
| Claude Code | `claude -p --dangerously-skip-permissions` | Added 2026-12-10 (`--tools claude`). Local model via the Anthropic-style `/v1/messages` route. Dry run passes; one short real run (create a file) worked in 15 s; no pilot runs yet |
| Aider | `aider --message` | First. Baseline; edits files, does not explore |
| Continue | `cn -p` | Later, if used in the editor |
| Codex | `codex exec` | Later; compatibility with the model server untested |
| Claude Code | `claude -p` | Later; needs an Anthropic-style endpoint, untested |

Record each tool's version with every run.

## Before any score is trusted

1. **A known-good answer for the checker.** One output per pilot task that should pass, so a `FAIL` means the builder's
   mistake. The older `output/` attempts predate spec changes and do not serve.
2. **A dry run with a stand-in model** (fixed replies) through the whole loop, before real model time is spent.
3. **A sandbox test:** from inside, reading this repository and `~/.ssh` fails.

## Stage 0 findings (2026-12-09)

The known-good outputs are `harness/baseline/task-NN/`, built from the best Coder-Next outputs with only the failing lines
fixed. `python3 harness/baseline.py` checks them. They pass `check.py`, which tests presence, not correctness: they were
not reviewed beyond the lines that failed. **They are an answer key: never copy them into a builder's folder or a
repository copy.**

- **Checker fixed:** task 7 told the builder to write `CF_DNS_API_TOKEN` into the `.env` file (step 5) while the checker
  reported any use of that name as forbidden. It now flags a use only when the name is not written as `NAME=`. First-round
  results recorded before this fix, for task 7, count that line against the model wrongly.
- **Real mistakes seen in pilot runs:** the flow record to another guest's file left out (tasks 1 and 12); a flow named
  `ssh` instead of `tcp/22`; a record for SSH labelled `proxy-https`; no proxy variables for Traefik.
- **Checker accepts one layout only:** the image must appear in the playbook, so an image in a compose template fails.
- **Tool difference:** Aider cannot make a file executable, so "smoke test is not executable" says nothing about the model.

## Pilot and repeat results (2026-12-09 to 12-10)

Tasks 1, 7 and 12. Numbers are `FAIL` lines left after the one fix round; the full table is `summary.md` in the results
folder. Runs 2 and 3 of the same cell are not independent: several came out with the same token counts and times, so
treat each such pair as about one sample.

**Coder-Next Q8_0, three runs each (after fix):**

| Task | Aider | OpenCode | Claude Code |
|---|---|---|---|
| 1 | 3, 3, 4 | 2, 2, 0 | 5, 3, 2 |
| 7 | 3, 24, 21 | 4, 2, 20 | 1, 9, 1 |
| 12 | 2, 21, 21 | 1, 1, 1 | 0, 2, 2 |

- OpenCode was steadier: 8 of 9 runs ended with four or fewer failures, 6 to 15 minutes each. The outlier (task 7 run 3)
  got the proxy connection records wrong.
- Aider was good on run 1 of each task, then collapsed on tasks 7 and 12 in runs 2 and 3: reply-cap hits (32768 tokens),
  no usable files for task 12, 18 to 33 minutes. Cause not yet investigated.
- Every Aider run has one failure for the smoke-test exec bit, a tool limit (see stage 0).
- Claude Code (added 2026-12-10, Anthropic-style messages route) was the most even: after the fix round no run had more
  than 9 failures, and 7 of 9 had 3 or fewer. Time per run 7 to 58 minutes; task 7 is slow (13 to 58 minutes, one run
  hit the reply cap twice). About 6k tokens of system prompt per request. Task 1 never reached 0: its flow-record
  mistakes (records addressed to the wrong guest) survive the fix round.
- All 27 runs finished normally. No writes outside the sandbox.

**Qwen4-35B-A3B Q8_0, one run each (not repeated): inconclusive.** Slow (17 to 60 minutes), cap hits or context errors in
five of six runs, one error and one timeout. Aider task 12 ended worse after the fix (21 to 36). The only clean result
was OpenCode task 12 (0 failures, 48 minutes). Read from the logs on 2026-12-10:

- **Not a slot split.** Every load logged `n_slots = 4, n_ctx_slot = 131072, kv_unified = true`: one 131k cache shared
  by all slots, same as Coder-Next. The "context size exceeded" errors are that shared cache filling: OpenCode sessions
  ran 28 to 45 requests and 65k to 128k tokens of output, and OpenCode retried the failed request nine or more times.
- **Runaway repetition, once:** Aider task 7, fix round, wrote 13,174 lines of `#` up to the reply cap. The other cap
  hits were long outputs, not loops.
- **Build:** ran on the upstream llama.cpp build only. The catalogue says the architecture (`qwen4exp`) is in the fork's
  source and was never load-tested; the fork entry `qwen4-35b-a3b-q8-nathanw` was never run.
- **Settings:** catalogue defaults ("not tuned"): no sampling, thinking or reasoning setting; the harness fixes
  temperature 0.2. Not yet checked: the model card's sampling advice, a thinking switch, the chat template.
- **Second-hand input (a video review of this model, 2026-12-10):** new architecture (30 of 40 layers gated delta net,
  10 sparse attention with an indexer, an n-gram table, multi-token-prediction heads); engines still being tuned; it
  completed a 19-task terminal benchmark first try on a Q4 quant with high reasoning; the reviewer rates Qwen 3.8 Flash
  Next and GLM Flash above it. Not verified here.

Likely causes, in order: engine support for the new architecture, unset reasoning level or sampling, a context that
fills in long sessions. None is confirmed, so the runs say little about the model.

**GLM:** not run in this harness. An earlier Aider run on the 22-item eval set was stopped at 0 of 22 (see
proxmox-homelab `docs/vscode-model-eval/`).

**Caveats:** the checker tests presence, not correctness; no output has been reviewed by hand yet; first-round task 7
results predate the checker fix; one model repeated three times, the other not.

**Claude Code notes (2026-12-10):** llama-server on Framework answers on `/v1/messages`. Claude Code does not know local
model names and assumes a 1M-token window, so the harness sets `CLAUDE_CODE_AUTO_COMPACT_WINDOW` to 131072. Every
request carries a large system prompt and tool list (about 6k tokens before any work). All model names (Opus, Sonnet,
Haiku, small-fast, subagent) are mapped to the one local model.

## Retest plan for Qwen4-35B (after the Claude Code repeats free the GPU)

Each step is one short change, one small task (task 12, OpenCode and Claude Code), compared with the same task on
Coder-Next. Stop at the first step that fixes the failures and write it down.

1. ~~**Fork build**~~ **Tried 2026-12-10: cannot load.** The fork build (20261112-629d2f7b4, built before the model
   existed) stops with `unknown pre-tokenizer type: 'qwen4'`, so the catalogue's "architecture is in the fork's source"
   was not enough. Only the upstream build (20261206) loads this model. A newer fork build would be needed to compare
   engines; the failed swap also unloaded Coder-Next (nothing loaded afterwards).
2. ~~**Settings**~~ **Done 2026-12-10, see results below.** Read the model card for sampling and the thinking or reasoning switch (a chat-template argument, set per
   request by the proxy). Try thinking off, then on at the card's level; record which the harness sends.
**Step 2 results (task 12, upstream build, one run per cell, profiles in `harness/profiles.py`):**

| Profile | Tool | Failures, first pass to after fix | Minutes |
|---|---|---|---|
| think (temp 1.0, cap 65536, effort high) | OpenCode | 18, error, no fix round | 57 |
| think | Claude Code | 21 to 0 | 78 (one cap hit) |
| nothink (temp 0.7, cap 32768, thinking off) | OpenCode | 3 to 1 | 10 |
| nothink | Claude Code | 2 to 0 | 12 |

Thinking off matches Coder-Next on this task (Coder-Next: 6 to 10 minutes, 0 to 2 failures after the fix). Thinking on
is six times slower and only reached the same quality once, in Claude Code. Single runs on one task: tasks 1 and 7 were
not retried with the nothink profile, and the earlier bad results there came from default settings (temp 0.2, cap 32768,
thinking on).
Claude Code sends its own thinking and effort settings; the server turned them into `reasoning_effort=high`, which
clashed with `enable_thinking=false` (first nothink Claude Code run: 11 of 11 requests rejected). The proxy now drops
those fields from the request when a profile sets the reasoning mode.

**Nothink on tasks 1 and 7 (2026-12-10, one run per cell, same profile):**

| Task | Tool | Qwen4 nothink, failures first pass to after fix | Minutes | Coder-Next, three runs |
|---|---|---|---|---|
| 1 | OpenCode | 3 to 3, error (fix round exit 1, nothing recorded) | 54 | 6/10/10 to 2/2/0, 7 to 9 min |
| 1 | Claude Code | 5 to 2 | 37 | 5/11/6 to 5/3/2, 7 to 10 min |
| 7 | OpenCode | 11 to 8 | 15 | 27/7/22 to 4/2/20, 7 to 15 min |
| 7 | Claude Code | 3 to 0 | 23 | 20/13/10 to 1/9/1, 13 to 58 min |

With thinking off, Qwen4 in Claude Code is as good as Coder-Next or better on all three tasks (2 to 0, 5 to 2, 3 to 0)
and no run hit a cap, but it is slower on task 1. OpenCode is weaker: task 1 ended in an error and task 7 left 8
failures. Single runs, so the OpenCode gap may be noise; not yet repeated three times.

**Context raised (2026-12-10).** The OpenCode task-1 error above was the context limit: round 1 used 99 requests and 5.1M
prompt tokens, and every fix-round request was then rejected with `Context size has been exceeded` (inferred; the server
journal was not readable). Framework's catalogue entry `qwen4-35b-a3b-q8` (`/etc/llama-builds/added.json`) now has
`ctx_size` 262144 (was 131072; backup `/root/added.json.bak-20261210`; applied with `llama-builds swap-config`, 56 GB
memory still free). The harness tells the tools that window for models starting with `qwen4-` (`context_for` in
`harness/tools.py`); other models stay at 131072. Rerun, OpenCode nothink task 1: 4 to 2 in 13 minutes (56 requests,
1.9M prompt tokens), no errors. The first attempt is kept as `r1.old-*`. The nothink cells for tasks 7 and 12 above ran
at the old window and were rerun the same day:

| Task | OpenCode nothink, 131072 window | OpenCode nothink, 262144 window |
|---|---|---|
| 7 | 11 to 8 failures, 15 min | 12 to 8, 9 min (32 + 38 requests, no errors) |
| 12 | 3 to 1, 10 min | timeout at 3600 s, 21 failures, no fix round |

Task 7 did not change with the larger window. The task 12 run looped: 526 requests, 46.6M prompt tokens, only 35k
completion tokens, and no files written (only empty directories). About 500 turns were `find`, `git log`, `git cat-file`
and `ls` on `/work` and the output folder, plus an early `execute` call searching for a "write file" tool and a hunt for
the packet's helper files (`ask.sh`, `check.py`) that do not exist in the sandbox. The 8 context-exceeded messages came
late in the loop, so there the window was a symptom, not the cause. Why it never wrote the files is not known; the
earlier run of the same cell did. The 131072-window cells are kept as `r1.old-ctx131k`.

**Task 12 repeats (OpenCode nothink, 262144 window, 2026-12-10):**

| Run | Result | Minutes | Requests |
|---|---|---|---|
| r1 | timeout, 21 failures, no fix round | 60 | 526 |
| r2 | timeout, 3 failures, no fix round | 60 | 355 |
| r3 | done, 1 to 0 failures | 19 + 1 | 58 + 7 |

Two of three runs looped to the 3600 s limit, in different ways. r1 probed with `find`, `git` and `ls` and wrote no
files. r2 wrote 41 files, then spent about 270 turns re-running `grep -n` and `sed` on its own `GAPS.md` and never reached
the fix round. r3 was clean. With the earlier 131072-window run (3 to 1, 10 min) that is two finished and two looped on
this task; the loops happened at the larger window, so the window is not the cause. Coder-Next's three OpenCode runs on
task 12 all finished in 6 to 8 minutes with 1 failure after the fix. Qwen4 nothink in OpenCode is therefore not reliable
on this task; in Claude Code its nothink cells all finished, but only one run each (not repeated).

**Claude Code repeats, nothink (2026-12-10, three runs per task, failures first pass to after fix):**

| Task | r1 | r2 | r3 | Minutes | Coder-Next, three runs |
|---|---|---|---|---|---|
| 1 | 5 to 2 | 4 to 0 | 4 to 0 | 20 to 37 | 5/3/2 after the fix, 7 to 10 min |
| 7 | 3 to 0 | 11 to 0 | 3 to 0 | 23 each | 1/9/1 after the fix, 13 to 58 min |
| 12 | 2 to 0 | 3 to 0 | 1 to 0 | 12 to 25 | 0/2/2 after the fix, 7 min each |

No run looped, timed out or hit a cap. r1 of each task ran at the 131072 window and r2 and r3 at 262144; nothing was
near a limit, so this does not appear to matter. A first attempt of task 1 r2 broke when Framework unloaded the model
(cause unknown; llama-swap restarted about 19:22 local and the journal was not readable); it is kept as `r2.old-*`
and the cell was redone.

**Conclusion so far (Qwen4-35B-A3B Q8, upstream build):** thinking off, in Claude Code, is its best pairing: 9 of 9 runs
finished, 8 ended with 0 failures after the fix and 1 with 2, equal to or better than Coder-Next on all three tasks, though slower on tasks 1 and 12.
OpenCode is unreliable for it (task 1 context error at 131072, task 12 looped in two of three runs at 262144). Thinking
on is much slower and not better. Aider with nothink is the weakest pairing (see below). Not yet tested: GLM Flash, Qwen 3.8 Flash Next.

**Aider, nothink (2026-12-11, three runs per task, 262144 window, failures first pass to after fix):**

| Task | r1 | r2 | r3 |
|---|---|---|---|
| 1 | 23 to 14 | 8 to 1 | 8 to 5 |
| 7 | 24 to 24, no files | 24 to 4 | 24 to 24, no files |
| 12 | 3 to 3 | 21 to 4 | 21 to 21, no files |

Three of nine runs ended in under 30 seconds with no files written and a few hundred tokens. In the one I read (task 7
r1) the reply was a tool-call-shaped fragment and a directory listing, not Aider's whole-file blocks, so Aider recorded
nothing; I did not read the other two. When files were written the results were mixed (best cell: task 1 r2, 1 failure).
Aider is unreliable for Qwen4 nothink, behind Claude Code and OpenCode. Coder-Next in Aider was also uneven (task 7 r2
and r3 left 24 and 21 failures; task 1 left 3, 3 and 4).

## Qwen 3.8 Flash Next Q4 (2026-12-11, upstream build, UD-Q4_K_XL, 131072 window)

Settings: profiles `flash-think` and `flash-nothink` in `harness/profiles.py`. Sampling comes from a mirror of the model
card (interfaze.ai; the official card was not reachable). The model thinks by default; `enable_thinking: false` turns
thinking off (checked on the Framework server), and `reasoning_effort: "off"` is rejected by its template. Only
`flash-nothink` has been run. One run per cell, except the OpenCode repeats below.

| Tool | Task 1 | Task 7 | Task 12 |
|---|---|---|---|
| Claude Code | error, 19 (3 min) | error, 24 (3 min) | error, 21 (3 min) |
| OpenCode | 5 to 0 (16 min) | error, 13, no fix round (41 min) | 4 to 0 (18 min) |
| Aider | 7 to 3 (7 min) | 24 to 24, no files (12 min) | 21 to 8 (7 min) |

- **Claude Code never ran the model.** The server rejects every request with `System message must be at the beginning`
  (a check in this model's chat template; Claude Code sends system content later in the conversation). A patched template on
  Framework would be needed; not tried, and it would no longer be the stock template.
- **OpenCode** finished 2 of 3 with 0 failures after the fix, in 16 to 18 minutes, which is in Coder-Next's range for
  tasks 1 and 12 (Coder-Next 7 to 9 min). Task 7 exited with code 1 after 41 minutes (108 requests, 5.6M prompt
  tokens, no request errors) before the fix round; the cause is not known and the context window was not the reason
  that I could see.
- **OpenCode repeats (three runs per task, 2026-12-11):**

  | Task | r1 | r2 | r3 | Minutes |
  |---|---|---|---|---|
  | 1 | 5 to 0 | 0 to 0 | 7 to 2 | 16 to 27 |
  | 7 | error, 13, no fix round | error, 9 to 9 | 10 to 1 | 41, 111, 20 |
  | 12 | 4 to 0 | 5 to 2 | 2 to 0 | 14 to 25 |

  Tasks 1 and 12 all finished with 0 to 2 failures after the fix. Task 7 errored in two of three runs (r2 took 111 minutes
  and still left 9 failures); the causes are given in the task 7 rerun below. Against Coder-Next in OpenCode
  (t1 2/2/0, t7 4/2/20, t12 1/1/1) it is similar on tasks 1 and 12 but slower, with the two task 7 errors; against Qwen4 it
  is steadier on task 12 (Qwen4 looped in two of three runs). Order in OpenCode so far: Coder-Next, then Flash Next, then Qwen4.
- **Task 7 errors, looked into and rerun (2026-12-11):** r1's exit 1 was OpenCode's Web Search permission prompt being
  cancelled (no one to answer it unattended); r2 ran out of context ("Context size has been exceeded", 131072) in the fix
  round. The harness now denies `websearch`, `webfetch` and `codesearch` in the OpenCode config (`harness/tools.py`;
  checked with `opencode debug config`). Rerun of r1 and r2 with web tools denied:

  | Run | Result | Minutes |
  |---|---|---|
  | r1 | error, 18, fix round never completed | 97 |
  | r2 | 12 to 8 | 27 |
  | r3 (kept) | 10 to 1 | 20 |

  The new r1 error is the same context exhaustion as the old r2 (11 retries of "Context size has been exceeded" in the
  fix round), so with web search out of the picture all three task 7 errors are the 131072 window, not the tool. Raising
  the window is possible but Flash Next already leaves only 1.6 GiB available (see Memory use). Task 7 across all runs
  with the fix: one clean (10 to 1), one 12 to 8, one error at the window; it is Flash Next's weak spot in OpenCode.
- **Aider** is weak, as for the other models: task 7 wrote no files, task 1 and task 12 left 3 and 8 failures. All nine
  runs finished, with no errors and no cap hits.
- **Best pairing so far: OpenCode** (0 failures after the fix on 2 of 3 tasks, 16 to 18 minutes). Claude Code could not
  be tried. Not yet run: `flash-think`, repeats.
- The old note that this model hit a 32k reply cap in Aider came from a thinking-on test; no cap hits so far with thinking off.

3. **Context:** raise `--ctx-size` for this model (only 10 layers keep a growing cache, so the memory cost should be
   small; confirm the model's real maximum and measure the cost). Needs an added.json edit and a swap-config on
   Framework: an operator-visible change, so ask first.
4. **Quant:** only if steps 1 to 3 leave it slow: a Q4 build (the reviewer's recommendation for this hardware) is a
   download and a catalogue add, not a test change.
5. If it then runs cleanly, repeat tasks 1, 7 and 12 three times per tool like Coder-Next.

Also worth adding to the model list, from the same review: **Qwen 3.8 Flash Next** (in the catalogue with fork, upstream
and HIP builds) and **GLM Flash**. Neither has run in this harness.

## Memory use on Framework (2026-12-11)

Framework's GPU memory is ordinary system RAM (about 122 GiB in total), so a model's cost is its GPU allocation (GTT)
plus what the server holds as normal host memory. Both come from the history Grafana uses: `amdgpu_gtt_used_bytes`,
`node_memory_AnonPages_bytes`, `node_memory_MemAvailable_bytes`, `node_memory_Cached_bytes` and the swap metrics in
VictoriaMetrics (monitoring-stack, port 8428, 90 days kept, `stack="framework"`). Method: for every harness run, take the
30-second samples inside its time window (start time and round durations from `result.json`), drop samples where GTT is
below 30 GiB (load and unload moments), and take the peak or lowest value per model. Runs covered: 27 Coder-Next, 10
Flash Next, 31 Qwen4 (131072 and 262144 windows split by when the context was raised, 2026-12-10 16:20).

| Model, window | Peak GTT | Peak host anon | Lowest available | Lowest page cache | Peak swap used |
|---|---|---|---|---|---|
| Coder-Next Q8 (fork), 131072 | 83.6 GiB | 9.3 GiB | 27.1 GiB | 24.7 GiB | 0.1 GiB |
| Flash Next Q4 (upstream), 131072 | 83.7 GiB | 35.1 GiB | **1.6 GiB** | 0.4 GiB | 6.7 GiB |
| Qwen4-35B-A3B Q8 (upstream), 131072 | 40.5 GiB | 31.1 GiB | 48.9 GiB | 46.7 GiB | 0.1 GiB |
| Qwen4-35B-A3B Q8 (upstream), 262144 | 44.7 GiB | 31.0 GiB | 44.6 GiB | 42.4 GiB | 0.1 GiB |

- GTT is set when the model loads (the KV cache is allocated up front) and stays flat during a run. Doubling Qwen4's
  window costs about 4 GiB.
- The GPU's GTT cap is `ttm.pages_limit` 29360128 pages (112 GiB). Coder-Next and Flash Next use 84 GiB of it, so the
  28 GiB Grafana shows as "free" GTT is headroom under that cap, not free RAM. The limit that binds is physical RAM:
  GTT plus host anon must fit in about 122 GiB with room for the system.
- **Flash Next is the tight one:** 83.7 GiB GTT and 35.1 GiB host anon leave 1.6 GiB available at the lowest point, no
  page cache, and 6.7 GiB of swap in use. It ran without errors, but that is little margin. Coder-Next leaves about
  27 GiB and Qwen4 45 to 49 GiB.
- Caveats: 30-second sampling can miss short spikes; the peak and lowest figures per model come from different moments, so
  they do not add up exactly; I do not know why Qwen4's host anon (31 GiB) is much larger than Coder-Next's (9 GiB); GLM Flash
  and larger windows for the other models are not measured.
- Tuning the GTT cap (`ttm.pages_limit`, a kernel setting that needs a reboot and a model reload): set it just above the
  chosen model's GTT so the rest of RAM stays with the host. Not changed yet.

## Not tested: running deployments

OpenCode can run shell commands (`provision.sh`, `ansible-playbook`, `terragrunt plan`, `ssh`), so it can in principle
drive a deployment. This harness cannot show it: the sandbox has no network, no `~/.ssh`, no repository and no secrets,
and the tasks only write files. Points for any future test:

- Production commands need the operator's `TASK_APPROVAL`, so a model would run only read-only and `--check` commands;
  the operator runs the real apply.
- The runs use `--auto` (approve every tool call). A deployment test would need OpenCode's normal permission prompts or
  an allow-list of read-only commands.
- The skill is different from writing files: many turns of run, read long noisy output, change one thing.
- A possible stage, read-only on `pve`: `--syntax-check`, `provision.sh --check` on one stack, diagnose a deliberately
  broken playbook, explain a plan. Not designed or approved yet.

## Scoring

- Compare `FAIL` counts per task, never summed across tasks: a missing file cascades into many lines.
- `check.py` confirms presence, not correctness. Tasks 4, 6, 13 and 14 build no guest and get few checks.
- Review the best output per (model, tool) by hand against [acceptance.md](acceptance.md).
- At least three repeats per combination before calling a difference real.

## Stages

| Stage | Runs | Done when |
|---|---|---|
| 0. Checker baseline | none | A passing output exists for tasks 1, 7 and 12 |
| 1. Runner and sandbox | stand-in only | The dry run and the sandbox test pass |
| 2. Pilot | tasks 1, 7, 12 × 2 models × 2 tools × 1 | Done 2026-12-09 |
| 3. Repeats | the same × 3 | Coder-Next done (OpenCode steadier); Qwen4-35B and GLM not repeated |
| 4. Wider | other guest tasks, GLM, repository mode, other tools | Decided after stage 3 |

All 14 tasks × 3 models × 2 tools × 3 repeats would be 252 runs, likely several days of model time.

## Where things go

- Runner: `harness/` in this repository.
- Results: a folder outside the repository (workspaces, logs, reports). Summaries worth keeping are written back here.

## Open points

- Network restriction for the sandbox: settled. No network; a Unix socket to a proxy that forwards only chat requests.
- Wall-clock limit per run: 3600 s per tool invocation for now; revisit after the pilot.
- Reply cap and temperature: 32768 and 0.2 for every model, set by the proxy and recorded.
- Which target repository `--target` points at for the syntax check.

## New-task sweep: Coder-Next vs Qwen4 nothink in Claude Code (2026-12-11/12, tasks 3, 5, 9, 13)

Question: does Qwen4 (thinking off, Claude Code) keep its lead on tasks neither model had seen? Four tasks, three runs each, both
models. Coder-Next ran with the default settings at 131072 context, Qwen4 with the `qwen4-nothink` profile at 262144.
Failures first pass to after the fix; a timeout means the 60 minute limit hit and there was no fix round.

| Task | Coder-Next, three runs | Qwen4 nothink, three runs |
|---|---|---|
| 3 DNS server | 7 to 0, 10 to 7, 12 to 7 (7 to 16 min) | 6 to 8, 5 to 0, 8 to 8 (15 to 49 min) |
| 5 secrets store | 13 to 2, 8 to 0, 9 to 0 (11 to 12 min) | timeout 8, timeout 17, 6 to 0 (20 to 60 min) |
| 9 single sign-on | 11 to 11, 16 to 9, 9 to 3 (7 to 39 min) | 3 to 0, 6 to 0, 6 to 1 (17 to 71 min) |
| 13 log forwarding | 2 to 0, 0, 0 (7 to 13 min) | timeout 1, 1 to 0, timeout 1 (10 to 60 min) |

- **Coder-Next finished all 12 runs**, 6 with 0 failures after the fix, in 7 to 16 minutes except one task 9 run (39).
- **Qwen4 timed out in 4 of 12 runs** (task 5 twice, task 13 twice). Two of the task 13 timeouts had only 1 failure at
  the time, so the work was close to done; the run kept going past the limit. Its eight finished runs ended with 0, 0, 0, 0, 0, 1, 8 and 8 failures after the fix.
- **Qwen4 is much better on the hardest task (9):** 0, 0, 1 failures against 11, 9, 3. It is worse on task 3 (8 failures
  in two of three runs) and unreliable on tasks 5 and 13 because of the timeouts.
- **Reading:** the earlier 9 of 9 clean result for Qwen4 in Claude Code on tasks 1, 7 and 12 does not carry over to every
  task. Qwen4 gives the best output when it finishes, and on the hardest task, but a third of these runs hit the time limit and
  it takes two to five times as long. Coder-Next is the steadier pick; Qwen4 is the pick when the task is hard and time is
  not a concern. Over all 21 Claude Code runs per model (tasks 1, 7, 12 plus these four), Qwen4 had 15 runs
  ending with 0 to 2 failures (13 with none), 2 with 8 and 4 timeouts; Coder-Next had 13 ending with 0 to 2 (7 with
  none), 8 with more, and no timeouts.

## Gufo engine (2026-12-12): Qwen4 Q8, thinking off, tasks 1, 7, 12

Gufo (gufo.blog, MIT, version 0.41.0) is an inference engine for Strix Halo that reads the same GGUF files. It was built from
source on Framework for this test and run beside llama.cpp, one model at a time; nothing in the Ansible, `llama-builds` or
`llama-swap` configuration was changed (the llama-swap model was unloaded while Gufo ran, and Coder-Next is put back at the end).

**Setup**
- Build: tag v0.41.0 in `/storage/gufo/src`, installed to `/storage/gufo/install`. Ubuntu packages added: libicu, libwebp,
  libopus, the ffmpeg libraries and `ffmpeg`, hipblaslt, rocwmma, `libxrt-dev` (configure wants XRT headers; the NPU is not
  used), `uuid-dev`, `g++-16`, rust 1.93. It has to be built with GCC 16: with GCC 15 the final link fails on a C++ library
  mismatch. It was built against Ubuntu's ROCm 7.1; `gufo diagnose` passes except two warnings (GTT 112 GiB, where it
  suggests 118; and the NPU, which XRT cannot open and which we do not use).
- Server: `gufo serve --host 127.0.0.1 --port 8090 --sessions 1 llm --context 262144 --speculative off --think off
  --presence-penalty 1.5 --min-p 0 --repeat-penalty 1.0 --cache-ram-bytes 8 GiB`, the model loaded in 10 s. The harness
  reached it through an ssh port forward. No authentication on the server.
- Settings: Gufo's `/v1/messages` route (Claude Code) rejects `chat_template_kwargs` and `reasoning_effort`, so thinking off
  and the penalties are server start options, and the per-request fields are only temperature 0.7, top_p 0.8, top_k 20 and
  max_tokens (profile `qwen4-nothink-gufo`; same values as `qwen4-nothink`). The proxy drops the tool's own reasoning
  settings for that profile (`strip_reasoning`), and `--external` tells the harness not to load models through llama-swap.
- Speculative decoding is off, so this is a like-for-like engine comparison, not Gufo's fastest mode.

**Results, Qwen4 on Gufo (three runs per cell, failures first pass to after fix, minutes)**

| Tool | Task | r1 | r2 | r3 |
|---|---|---|---|---|
| Claude Code | 1 | timeout, 6 (60) | 4 to 4 (7) | 3 to 0 (7) |
| Claude Code | 7 | 10 to 16 (8) | 11 to 0 (44) | 10 to 0 (13) |
| Claude Code | 12 | 3 to 0 (40) | 3 to 0 (9) | 2 to 2 (59) |
| OpenCode | 1 | 3 to 2 (8) | 3 to 4 (107) | 7 to 0 (14) |
| OpenCode | 7 | 11 to 0 (13) | 15 to 0 (10) | 18 to 10 (56) |
| OpenCode | 12 | 4 to 0 (8) | 4 to 0 (10) | 3 to 0 (58) |

Over the nine runs per tool, finished with 2 or fewer failures after the fix: Claude Code 6 (5 with none, 1 timeout, median 13
min), OpenCode 7 (6 with none, no timeouts, median 13 min).

**Against Qwen4 on llama.cpp, same tasks**

| Tool | Engine | Runs | Clean (0 to 2) | Zero | Timeouts or errors | Median |
|---|---|---|---|---|---|---|
| Claude Code | llama.cpp | 9 | 9 | 8 | 0 | 23 min |
| Claude Code | Gufo | 9 | 6 | 5 | 1 | 13 min |
| OpenCode | llama.cpp | 5 | 2 | 1 | 2 | 20 min |
| OpenCode | Gufo | 9 | 7 | 6 | 0 | 13 min |

- **Gufo is faster for the same work, about 1.8 times in Claude Code,** with the speculative modes off.
- **Claude Code is less reliable on Gufo (6 clean of 9 against 9 of 9).** The timeout is the same loop-until-limit
  behaviour as on llama.cpp (task 1 r1: 2304 requests in an hour, 6 small failures left in the files, no fix round).
  Task 1 is the weak spot on Gufo in both tools (6 timeout, 4, 3 to 0, 3 to 2, 3 to 4, 7 to 0).
- **OpenCode is clearly better on Gufo** than on llama.cpp (no timeouts, 7 of 9 clean against 2 of 5), but the llama.cpp
  OpenCode cell had only 5 runs, so the comparison is rough. Run times vary a lot on both tools (7 to 107 minutes); the slow
  ones are the long agent loops, not slow generation.
- Not tested: speculative modes (MTP, DFlash2), the Q4 quant, Qwen4 with thinking on. Flash Next on Gufo is below.

## Gufo engine: Qwen 3.8 Flash Next Q4, thinking off, tasks 1, 7, 12 (2026-12-12)

Same Gufo build and server options as above, model `UD-Q4_K_XL`, context 131072, profile `flash-nothink-gufo`. It loaded in 64 s
(about 81 GiB resident, 35 GiB of host memory left). Run 11:39 to 16:37, 18 runs, no errors, no timeouts. Coder-Next was put
back on llama-swap afterwards.

**Claude Code works with Flash Next on Gufo.** On llama.cpp it cannot (the chat template rejects a non-first system message,
all three runs errored in 3 minutes). Gufo applies the template without that failure.

**Results (failures first pass to after fix, minutes)**

| Tool | Task | r1 | r2 | r3 |
|---|---|---|---|---|
| Claude Code | 1 | 5 to 2 (15) | 6 to 0 (16) | 7 to 4 (13) |
| Claude Code | 7 | 12 to 0 (30) | 11 to 8 (21) | 13 to 2 (22) |
| Claude Code | 12 | 4 to 0 (16) | 2 to 0 (14) | 4 to 0 (14) |
| OpenCode | 1 | 5 to 4 (14) | 6 to 5 (16) | 6 to 0 (16) |
| OpenCode | 7 | 5 to 1 (17) | 10 to 0 (14) | 5 to 0 (21) |
| OpenCode | 12 | 2 to 0 (15) | 4 to 0 (15) | 1 to 0 (10) |

| Tool | Engine | Runs | Clean (0 to 2) | Zero | Timeouts or errors | Median |
|---|---|---|---|---|---|---|
| Claude Code | llama.cpp | 3 | 0 | 0 | 3 (template) | n/a |
| Claude Code | Gufo | 9 | 7 | 5 | 0 | 15.5 min |
| OpenCode | llama.cpp | 9 | 7 | 4 | 1 (context) | 19.9 min |
| OpenCode | Gufo | 9 | 7 | 6 | 0 | 15.3 min |

- Flash Next on Gufo is steady: every run finished, run times 10 to 30 minutes, no loops. Qwen4 on Gufo had a timeout and
  runs up to 107 minutes.
- Clean-run counts are the same as llama.cpp for OpenCode (7 of 9); Gufo removes the one context-limit error (task 7 r1) and is
  a little faster. The misses are task 1 (4, 5, 4 left) and task 7 r2 (8 left).
- Against Qwen4 on Gufo, Flash Next gives 7 of 9 clean in both tools (Qwen4: 6 and 7) with no timeouts, and the same
  pattern on task 1.
- Not tested: Flash Next with thinking on, speculative modes, quality of the generated files beyond check.py.

## Gufo with speculative decoding (MTP), Qwen4 Q8, thinking off (2026-12-12, stopped early)

Same Gufo build and profile as above, `--speculative mtp` using the model's own built-in predictor (same GGUF, draft limit 7).
Started 17:12; **stopped by the operator at 11 of 18 runs** (the 12th, OpenCode task 12 r2, was in a loop, about an hour in).
Coder-Next was put back afterwards. DFlash2 was not tested: it needs a separate drafter file that is not on the Framework.

| Tool | Runs | Clean (0 to 2) | Zero | Median |
|---|---|---|---|---|
| Claude Code | 6 | 6 | 3 | 13.6 min |
| OpenCode | 5 | 4 | 4 | 5.6 min |

- Quality is not different from Qwen4 on Gufo without MTP (6 and 7 of 9 clean there); one run got worse in the fix round
  (OpenCode task 7 r2, 15 to 21). Gufo's documentation says speculative decoding does not change the answers, only the speed.
- It is faster: most runs 4 to 8 minutes against a 13-minute median without it. Two Claude Code runs were still long (43 and
  53 minutes).
- Conclusion: speed only. The operator's priority is quality, so no further engine or speculative testing.

## Quality read: task 7 playbooks (2026-12-12)

check.py counts missing facts and forbidden values. It does not judge how the steps are done. The 11 `step/3` of the reverse
proxy were compared with the generated `deploy-proxy-2.yml` in 15 runs (Qwen4 on llama.cpp and Gufo with and without MTP, Flash
Next on Gufo, Coder-Next), reading the playbooks. Nothing was executed.

| Step | Qwen4 and Flash Next | Coder-Next |
|---|---|---|
| 1 root certificate checked first, from the repository, after the connection is up | yes | checks a path on the guest, before waiting for the connection |
| 2 every secret asserted non-empty | real `assert` with a message | `mandatory()` only, which lets an empty value through |
| 9 recreate the container only when start-time config changed | yes (change signals, handlers, or a saved config hash) | always `--force-recreate` |
| 10 and 11 order | zone and records after the stack is up; `unattended_upgrades` last | zone and records run as roles before the stack exists; `- role: unattended_upgrades` placed inside `tasks:` |

All of them keep `acme.json` from being overwritten and write the `.env` with mode 0600 and `no_log`. Coder-Next also hard-codes
the proxy URL, the DNS API address and two internal IDs, and some of its step comments only say "done elsewhere".

**Ansible keyword scan.** A YAML scan ([harness/ansible_scan.py](../harness/ansible_scan.py)) finds task keywords written as module
arguments (`register:` or `no_log:` indented under `copy:`) and `- role:` inside a `tasks:` list. Ansible rejects both when the
task runs; `--syntax-check` and check.py do not see them. It was not executed against Ansible here, so the claim that they fail
is from the module rules. Over the 27 task 7 playbooks (superseded reruns left out) it flags **9**:

- Coder-Next: 8 of 9 runs (Claude Code 3, OpenCode 2, Aider 3): `no_log`, `register`, `when` or `ignore_errors` inside module
  arguments, or `role:` in a task list.
- Qwen4 on llama.cpp, Claude Code, task 7 r1 (0 failures after the fix round): `register` inside four `copy` tasks.
- Nothing else: no Flash Next run, no Qwen4 run on Gufo (with or without MTP).

The scan is now part of the harness: `check()` runs it on every round, appends the findings to `check-N.txt` under a heading
and records them as `misplaced` in `result.json`; `summary.md` has a new "Misplaced" column (`-` for older runs). It is
**not** a FAIL line, so the fix round and the earlier results stay comparable. Whether to give the builder these lines in the
fix round is an open choice.

**Reading.** On task 7, Qwen4 and Flash Next are about level and clearly ahead of Coder-Next; check.py had them close. The
check.py pass of Qwen4 llama.cpp r1 hid a fatal-looking defect, so "0 failures" does not mean "runs".

## Next: Qwen4 for accuracy, correctness and quality (plan for 2026-12-13; nothing started)

Aim: better output from Qwen4-35B-A3B Q8, not speed. Candidates, in the order I would try them (each is a harness profile or
a small change; none needs a new engine):

1. **Give the fix round the scan lines** as well as check.py's FAIL lines; measure how many of the misplaced-keyword runs repair.
2. **Thinking on**, properly: it has one run per tool so far (pilot), and the reasoning budget may help the order-and-form steps
   that check.py cannot see. Costs time, and the timeout risk (loop to the one-hour limit) needs watching.
3. **Sampling**: lower temperature than 0.7 for code (for example 0.3), keeping the presence penalty; one profile each.
4. **Harder tasks** (5, 13) where llama.cpp timed out 4 of 12: find out whether the loop is the model repeating or a tool
   stuck on a failing command, from the tool logs, before changing anything.
5. **Scoring**: extend the quality read to a per-step rubric for tasks 1 and 12 as well, so a result is "steps done correctly"
   and not only "check.py failures".

Open choice for the operator: which of these to run first, and whether the fix round should see the scan.

## Step 1 done: score the first attempt, add checks (2026-12-13)

Agreed order for making the Qwen4 (llama.cpp, Claude Code) testing realistic: (1) first attempt as the headline plus extra
checks, (2) a short `CLAUDE.md` in the builder's workspace, tuned on tasks 1, 7, 9 and judged on 3, 5, 12, (3) repository mode,
(4) deploy the output to `pve-test-vm` (needs approval). Step 1 used no model time.

The harness now records `misplaced`, `invented_env` and `syntax` beside check.py and puts first-attempt results at the top of
`summary.md`. Existing runs were rescored on their final files (`rescore.md` in the results folder).

**Qwen4, llama.cpp, Claude Code, thinking off (21 runs, 7 tasks, after the fix round):**

| | Runs |
|---|---|
| Finished (not timed out) | 17 |
| No check.py failure | 13 |
| No check.py failure and no extra finding | 9 |
| First attempt with no check.py failure | 0 |

- Extra findings: misplaced keywords in 2 runs, an invented variable in 3, syntax check failures in none (a timed-out run or a
  task with no playbook is not syntax-checked).
- The invented names across all models are mostly proxy settings (`LAB_PROXY_URL`, `LAB_NO_PROXY`), although the packet gives
  the proxy address. `LAB_IP_<X>` names are not counted: the spec's naming convention gives them.
- Ansible itself confirms the `role:`-inside-`tasks:` defect found by the quality read (13 playbooks across all runs). It does
  not catch `register:` under module arguments; only the keyword scan does.

## Repetition loops (2026-12-13)

**Claude Code on llama.cpp did not run with the settings recorded for it.** `/v1/messages` copies only `temperature`,
`top_p`, `top_k`, `stream` and the chat-template settings. `presence_penalty` (sent 1.5, applied 0.0) and `min_p`
(sent 0.0, applied 0.05) were dropped, read back from the server's `/slots`. `/v1/chat/completions` applies them, so
Aider and OpenCode did get them: the Claude Code comparison with those tools on llama.cpp was not like for like. To set
them for Claude Code they must be server start flags.

**Loops.** Qwen4 sometimes runs one command hundreds of times until the time limit (seven llama.cpp transcripts had one
call 69 to 848 times; Gufo runs did it too). Each was cut just before a repeat and the next step sampled 8 times on the
chat route (prompt sizes within 4 tokens of the messages route). Exact repeats out of 56:

| Setting | After the first appearance | After six |
|---|---|---|
| As run (presence 0, min_p 0.05) | 29 | 56 |
| Intended (presence 1.5, min_p 0) | 22 | 56 |
| Presence penalty over the last 4096 tokens | 22 | 49 |
| DRY 0.8 | 14 | 32 |
| Thinking on | 24 | 54 |

No setting gets a model out of a loop. DRY's "escapes" were mostly the same command with a character corrupted
(`pve-lab` to `pve-vlab`), so it is unsafe for code. The points were chosen because the original run repeated there, so
the first column is not a rate of loops in general.

**Telling the model works.** Replacing the last result with "Blocked: you have already run this exact command ... do the
next step" gave exact or near-exact repeats on the next step of 6 of 56 after three repeats and 10 of 56 after six
(against 56 of 56). `harness/loop_guard.py` does this as a Claude Code hook (`run.py --loop-guard`). Not yet measured: its
effect on whole runs.

**The builder-guide sweep was stopped** at 6 of 18 runs: no consistent gain on first attempts in those six.

### Loop guard, first version (stopped at 8 of 18 runs)

Blocking a repeated call was not enough. Task 9 r2 was refused 560 times and sent the same `grep` every time: the
one-step replay above overstated the effect. Three other runs timed out in loops the guard could not see, hundreds of
slightly different probe files with the output untouched.

The guard now ends the turn after three refused repeats, and watches the contents of `output/`: a warning after 45 calls
with no change and the end of the turn after 70. Among 27 earlier Qwen4 runs that finished, 24 never went more than 39
calls without writing output; the other three went 155, 392 and 844. All 8 that timed out went at least 170 (counted
from Write/Edit calls in the transcripts, which is close to but not the same as what the guard sees). Not yet tried on
the model: whether the fix round recovers after an ended turn.

**Checker format problem.** Some "flow record missing" failures are records the model wrote as a bare list, without
`destination:` and `flows:`, which `check.py` ignores. On first attempts 91 records were reported missing; 20 of them are
in the final files in that form. The packet does not say what an addition to another guest's file must look like.

### Loop guard, second version: one round (2026-12-13)

Qwen4, Claude Code, thinking off, tasks 1, 7, 9, 3, 5, 12 once each, first attempt plus one fix round (`--continue`).
Results in `~/homelab-model-tests/guard2/`. As in all earlier Claude Code runs on llama.cpp, the presence penalty was
not reaching the server.

| Task | First attempt | After fix round | Minutes | Guard | No hook, three runs, after fix round |
|---|---|---|---|---|---|
| 1 | 8 (+2) | 4 (+2) | 29 | none | 2, 0, 0 |
| 3 | 6 | 0 | 29 | 6 calls blocked, turn ended twice | 8, 0, 8 |
| 5 | 2 | 0 | 28 | none | 8 (timeout), 17 (timeout), 0 |
| 7 | 2 | 0 | 21 | none | 0, 0, 0 |
| 9 | 9 | 0 | 28 | none | 0, 0, 1 |
| 12 | 1 | 0 | 20 | 1 call blocked | 0, 0, 0 |

Five of six runs ended with no FAIL lines and none timed out (no hook: 12 of 18 clean, 2 timeouts). Six runs are too few
to call that a difference, and the guard acted in only two of them. Task 3 shows that a run can finish cleanly after the
guard has ended a turn. First attempts are no better with the guard, as expected: it stops loops, it does not improve the
answer. The `+2` on task 1 are extra checks that the older runs did not have.

## Flash-Next on Gufo, harder tasks (overnight 2026-12-13/14)

Qwen 3.8 Flash Next Q4 on Gufo, Claude Code, thinking off, tasks 3, 5, 9, 13 three times each, with the loop guard and
fresh-session recovery available. Neither was ever needed: no call was blocked, no turn ended, no timeouts.
Results in `~/homelab-model-tests/night/`.

FAIL lines after the fix round, per run (a `T` is a run that hit the time limit):

| Task | Flash Next Q4, Gufo (this run) | Coder-Next Q8 (earlier) | Qwen4 Q8 (earlier) |
|---|---|---|---|
| 3 | 0, 0, 8 | 0, 7, 7 | 8, 0, 8 |
| 5 | 0, 5, 0 | 2, 0, 0 | 8T, 17T, 0 |
| 9 | 4, 0, 4 | 11, 9, 3 | 0, 0, 1 |
| 13 | 0, 0, 0 | 0, 0, 0 | 1T, 0, 1T |
| Runs with no FAIL | 8 of 12 | 6 of 12 | 5 of 12 |
| Total FAIL lines | 21 | 39 | 44 |
| Timeouts | 0 | 0 | 4 |
| Minutes per run | 8-27 | 6-39 | 10-71 |

The earlier columns are from other days, with no guard and llama.cpp without the presence penalty, so this is not a
controlled comparison. Task 13 r3 also has 2 findings from the extra checks (two variables the packet never names).

Remaining failures looked at:

- Task 9 r1: all four "missing" records are in the files, written as a bare list (the checker format problem above).
- Task 9 r3: the same four records really are missing.
- Task 3 r3: records filed under the new guest as destination instead of the guests it connects to.
- Task 5 r2: reads variables the packet forbids.

## Fresh-session recovery of unfinished runs (overnight 2026-12-14)

Four earlier Qwen4 runs that had hit the time limit, each given one new Claude Code session over its unfinished files,
with the checker's FAIL lines, the loop guard, and the corrected sampling (`qwen4-nothink-sent`, confirmed by reading
`/slots` on the server: presence penalty 1.5, min-p 0). `harness/recover.py`, results in
`~/homelab-model-tests/night/recover/`.

| Run that timed out | FAIL before | FAIL after | Files before / after | Minutes |
|---|---|---|---|---|
| Task 1 r2 (guard v1) | 7 | 2 | 18 / 18 | 9 |
| Task 5 r1 (guard v1) | 5 | 0 | 11 / 24 | 23 |
| Task 5 r1 (no guard) | 8 | 9 | 18 / 18 | 7 |
| Task 3 r1 (guard v1) | 21 | 7 | 0 / 16 | 8 |

All four sessions ended normally, with no blocked call or ended turn. Three improved and one got slightly worse. A new
session is not held by the loop that stopped the old one. Four trials say nothing about how often, and both the sampling
and the session changed at once, so their effects are not separated.

## Qwen4 with corrected sampling and fresh recovery (overnight 2026-12-14)

Qwen4 Q8 on llama.cpp, Claude Code, thinking off, tasks 3, 5, 9, 13 three times each. `qwen4-nothink-sent` (presence
penalty 1.5 and min-p 0 reach the server), loop guard, and a fresh session after a turn the guard ended or a time limit.
Results in `~/homelab-model-tests/night/`. The sweep stopped once on a garbled loop guard state file (simultaneous tool
calls; fixed by locking it) and was resumed; the damaged run is set aside as `task-05/r1.old-*` and was run again.

FAIL lines after two rounds (first attempt and one more), which is what earlier runs had; in brackets after a third
round, where there was one:

| Task | Runs | Flash Next Q4, two rounds | Qwen4 earlier (no penalty, no guard) |
|---|---|---|---|
| 3 | 0, 8, 0 | 0, 0, 8 | 8, 0, 8 |
| 5 | 9 (10), 9, 8 | 0, 5, 0 | 8T, 17T, 0 |
| 9 | 0, 12 (1), 0 | 4, 0, 4 | 0, 0, 1 |
| 13 | 1 (0), 1 (0), 0 | 0, 0, 0 | 1T, 0, 1T |

| | Qwen4 now, two rounds | Qwen4 now, with third round | Flash Next | Qwen4 earlier |
|---|---|---|---|---|
| Runs with no FAIL (of 12) | 5 | 7 | 8 | 5 |
| Total FAIL lines | 48 | 36 | 21 | 44 |

One round hit the 60 minute limit (task 5 r1, still writing files, not looping); earlier, four runs did. Runs took
16-74 minutes. The guard ended a turn in three runs.

**Reading:** the sampling fix, guard and recovery mostly stop runs from hanging. They did not make Qwen4's answers more
accurate at the same number of rounds. A third round helps, mostly on small leftovers, but not on task 5. Flash Next
was ahead on these tasks. Twelve runs a side, from different days for the earlier column, so small differences mean
little.

## Scoring changes and rescoring (2026-12-14)

Most remaining FAIL lines on tasks 3, 5, 9 and 13 were flow records (Qwen4 42 of 48, Flash Next 16 of 21, after two
rounds), and much of that was one mistake counted twice: a connection the new guest makes, filed under the new guest.

Changes:

- **Checker:** an addition written as a bare list, or without `destination:`, is read when it is in `flows/to/<guest>.yaml`.
  A record filed under the wrong guest, or with its ends swapped, is one `flow record misfiled` line instead of a
  "missing" and a "not in the spec" line. The line holds the same information as the two it replaces.
- **Packet:** `conventions.md` now shows what an addition to another guest's file looks like. Not yet tried on a model.
- **Harness:** each round's output is kept (`output-1`, `output-2`, ...), so later repair tests can start from a first
  attempt. Earlier runs kept only the final files.

**Saved runs rescored** (`harness/rescore_checks.py`, both checkers on the same final files; full table in
`~/homelab-model-tests/rescore-flows.md`). Night runs, tasks 3, 5, 9, 13, twelve runs each, after the last round
(third rounds included, so these are not the two-round figures above):

| | No FAIL, old | No FAIL, new | FAIL lines, old | FAIL lines, new |
|---|---|---|---|---|
| Flash Next Q4, Gufo | 8 | 9 | 21 | 13 |
| Qwen4 Q8, corrected sampling | 7 | 7 | 36 | 21 |

Flash Next stays ahead, by less. No earlier group changed order in clean runs on these tasks. Fix rounds in future runs
see the new packet and the new misfiled line, so their results are not directly comparable with those above.

## Paired repair experiment (2026-12-14)

Question: given the same first attempt, which model repairs it better? `harness/repair.py`. Each of Qwen4
(llama.cpp) and Flash-Next (Gufo) built six drafts in one pass (tasks 3, 5 x2, 9 x2, 13, loop guard on). Each
model then repaired all twelve in a fresh Claude Code session, given the packet, the files and check.py's FAIL
lines: 24 repair sessions, one round each. All on the Framework itself (no SSH tunnel), with swipl 9.2.9, ansible
core 2.20.1 and shellcheck 0.11.0; the checker gave the same FAIL lines there as on the workstation on six drafts.
Results: `~/homelab-model-tests/framework-repair-2026-12-14/` (copy of the Framework run folder).

First attempts (the same six packets):

| Builder | FAIL lines | Drafts with none | Minutes |
|---|---|---|---|
| Qwen4 | 15 | 1 of 6 | 155 |
| Flash-Next | 26 | 1 of 6 | 90 |

Repairs (FAIL lines before -> after):

| Reviewer | On Qwen4's drafts | On Flash-Next's drafts | All 12 | No FAIL after | Introduced | Minutes |
|---|---|---|---|---|---|---|
| Qwen4 | 15 -> 2 | 26 -> 2 | 41 -> 4 | 9 of 12 | 0 | 176 |
| Flash-Next | 15 -> 5 | 26 -> 11 | 41 -> 16 | 7 of 12 | 3 | 130 |

- Qwen4 was the better reviewer here, on both builders' drafts. 15 of Flash-Next's 16 remaining FAILs are
  environment variables the output must not read; Qwen4 left 3 of those and one missing playbook.
- Neither reviewer changes what it is not told about: findings of invented environment variables (extra checks)
  went 16 -> 16 (Qwen4) and 16 -> 13 (Flash-Next). "No FAIL" is not "correct".
- Ansible syntax check, run afterwards on the workstation: no findings on the 28 outputs that have a playbook.
  The other 8 have none (task 13 has no playbook; Flash-Next's first task 5 draft lacked its playbook, and Qwen4's
  repair of it did not add it).
- Qwen4 as reviewer had 24 repeated calls refused by the loop guard, and 5 turns ended; Flash-Next had none.
- Limits: four tasks, one repair per pair, presence-only checker, one reviewer prompt. Different engines and
  different build times, so this compares the two whole setups, not the two models alone.
