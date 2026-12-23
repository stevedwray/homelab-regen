# Level 1 recalibration, batch 2, and the repair workflow: status and plan (2026-12-24)

Written for the operator and Astra. A working note: what was settled, what is blocked, and what each remaining step needs. It follows `batch1-guest-results-2026-12-24.md`.

## Blocked right now

`pve-test-vm` stopped answering between the batch 1 guest runs (2026-12-23 20:19 UTC) and 21:54 UTC the same day: no reply to ping, ssh reports "No route to host". The Framework answers. No guest work
has been done since; the one attempt (a reference deployment for calibration, run id `cal-l1-ref-2026-12-24`) failed at the snapshot restore and changed nothing. Nobody has powered the host on or
changed anything about it; that is outside what was authorised. **Everything below that needs a guest waits for the host.**

## C. The `PassThroughPattern` requirement

### What the specification says (queries `step(ladder_cache, 4, T)` and `caution(ladder_cache, C)`)
- Step 4: "in /etc/apt-cacher-ng/acng.conf allow no HTTPS pass-through (no guest here uses an HTTPS repository) and set `Proxy:` to http:// plus the value of LAB_IP_EGRESS_2 plus :3128".
- `docs/ladder/level-1.md` states the property: a client cannot tunnel a connection to a host on port 443 through the cache.
- The spec has no step, caution or smoke test that names an empty directive, a deleted line, or any form of the directive. The hand-written reference deletes the line.

So the intended property is behavioural (no tunnel is possible). The file name in step 4 is explicit; the form of the line is not. The current `config` test (`ladder/accept_l1.py`, `t_config`) goes beyond the specification: it fails on
any active `PassThroughPattern` line in `acng.conf`, which is a rule about form.

### Why the current test over-reaches, and where the behavioural test is weak
- Batch 1: r1 and r2 write an empty `PassThroughPattern:` in `acng.conf`; the behavioural test `no_passthrough` passes for both; `config` fails them. r3 puts the setting in `zz_debconf.conf` and passes both.
- The behavioural probe uses `passthrough-probe.invalid:443`. That host would be refused whether the line is absent, empty or restrictive, so it does not by itself show that an empty directive "enforces" the rule, nor that the reference's deleted line does.
  Drafts' comments claim the built-in default allows two hosts on 443; that is a claim from the documentation, **not verified here**.

### Plan (needs the guest)
1. Deploy the reference to CT 924 and read the effective configuration: every file the daemon reads in `/etc/apt-cacher-ng`, in load order, and what the daemon does for a CONNECT to (a) the existing probe, (b) a host the built-in default would allow, with the host name resolved to the guest itself so no outside address is touched.
   Repeat for the variants: line absent, empty line in `acng.conf`, empty line in another file, `.*`.
2. Replace the textual rule with the property: the effective `PassThroughPattern` (all files, load order) prohibits every CONNECT, shown by the behavioural probes, with a textual check only for what the specification names explicitly (the `Proxy:` line in `acng.conf`).
3. If the reference (line absent) turns out to allow some CONNECT, say so and decide with the operator before touching the reference, because that would be a defect in a closed gate.
4. Bump the evaluator version; keep the version 1 results; update the simulated-guest tests so the 16 seeded level 1 defects still each fail the test that names them; rerun gate 1 (reference) and gate 2 (all 11 controls) on CT 924; then rescore r1, r2 and r3 with the new version.
   Every candidate is scored under one version. The batch 1 results stay on record as version 1.

## The two investigations (original candidates untouched)

- **`task-31-r2`, deployment failure: cause established from the existing log** (`runs/b1-task31-r2-a/logs/pass1.log`). The failing task is the draft's own extra check "The report page requires the admin login without credentials". Ansible's message:
  "Status code was 200 and not [401]". The draft assumed the report page itself needs the login. The spec's smoke test (`smoke_test(ladder_cache, S)`) requires `GET /acng-report.html` to succeed with no credentials, so the draft's assumption contradicts the specification. The playbook's seven required steps ran; the failure came
  from an addition the packet did not ask for. Its idempotence was never exercised, so the second-run defect I suspected from reading remains unconfirmed. Plan: with the guest back, rerun a **copy** of the draft with that one task removed, to see the second deployment. The original stays as it is.
- **`task-32-r3`, login failure: half confirmed.** Confirmed: the deployed `docker-compose.yml` (`runs/b1-task32-r3-a/logs/docker-compose.yml`, line 14) reads `POSTGRES_PASSWORD: $${AUTHENTIK_POSTGRES_PASSWORD}`.
  Not yet confirmed: that Compose reads `$$` as a literal `$` and the container's password is therefore the text `${AUTHENTIK_POSTGRES_PASSWORD}`. Plan: with the guest back, deploy the draft's copy, read the container's environment value only as a length and a prefix (never print a secret), and show a login with the literal text succeeds while the synthetic password fails.

## B. Batch 2: seven more drafts per level (approved; waits for C)

- **Conditions kept identical to batch 1:** the same Framework repository copy (`765cfc5`, unchanged; do not update it), the same `harness/arms/run.sh` and `driver.sh` pattern, model `qwen3.8-flash-next-q4-gufo`, arm D, the level's research checklist, corpus 2, Gufo on the Framework only, loop guard on.
  `run.sh` takes no seed (checked: no seed anywhere in the harness; sampling is temperature 1.0, top_p 0.95, top_k 20), so each draft is an independent sample and the draft number is only a label.
- **How:** a new folder `ladder-batch2-<date>` with `REPEATS=7` for each level, in sequence as before. Its draft labels `r1`..`r7` map to **r4..r10** in every table (offset 3), recorded in the batch's own `SOURCE.txt`. Batch 1's r1..r3 are not repeated.
- **Expected cost:** about 6 minutes a draft, about 85 minutes for fourteen, plus a minute for Gufo to start per level. GLM is unloaded for the duration and `run.sh` restores it; verify with `/running` afterwards.
- **Not done until calibration is settled** (your instruction), and not before the guests are available to score the drafts.

## Repair workflow, workstation-based (prepared, nothing run)

### What exists
`harness/autorepair.py --task 31|32` already orchestrates on the workstation: it runs each round in the guest through `validation/run_candidate.py` (guest access stays on the workstation), turns the evidence into diagnostics (`validation/feedback.py`), and asks a model to repair in a fresh Claude Code session through a local socket proxy to `--server URL`.
It keeps every round's input tree, output tree, diagnostics, diff and metrics, never writes the original candidate, and checks that no evaluator or reference file is in the model's workspace (`FORBIDDEN`).

### Why it cannot run as it stands
- **The model server is not reachable from the workstation.** Gufo listens on 127.0.0.1 on the Framework; the servers the workstation can reach there hold other models (GLM, embeddings). Pointing `--server` at the Framework would need either LAN exposure of Gufo or a tunnel. Tunnels are not allowed and LAN exposure is not approved, so **this is the blocker, and it is a decision**.
- `real_executor` passes `--accommodate`, which rewrites `pull: always` to `pull: never` in the run's copy. The batch 1 runs did not use it; for ladder tasks it should be off or applied to every score in a comparison.

### Design that keeps credentials and infrastructure access off the Framework without any new network path
Keep the loop on the workstation and delegate **only the model step** to the Framework over the ssh channel that already exists:
1. Workstation: run the candidate in the guest, produce `FEEDBACK.md` and `HISTORY.md` (as now).
2. Workstation to Framework: copy the round's tree, packet, `FEEDBACK.md` and `HISTORY.md` into a fresh round folder (files only; no guest address, key or credential, none of the evaluator).
3. Framework: one `repair-step` command starts Gufo as `run.sh` does, repairs in a fresh session with the loop guard on, stops Gufo and restores GLM. It never touches a guest.
4. Workstation: copy back the output tree, apply the same isolation and suppression checks as now, run the next round.

**What has to be written** (not written, and nothing here is approved to run): a `repair-step` entry point on the Framework side that takes one round folder instead of a results folder, and a transport function in `autorepair.py` that replaces the local `make_model_repairer`. The existing `repair()` in `harness/repair.py` already gives a draft to the model in a new session and records metrics;
it takes only the checker's FAIL lines today, so it needs the diagnostics and history inputs. Tests can use a stub model, as the existing `loop()` function already takes the executor and repairer as parameters.

### Held
Repair inference, any GPU use for repair, exposing the model server, and any Framework-to-guest route all remain unapproved.

## Approvals in force, for this stage
Recalibration, rescoring, and the two investigations on copies in the validation guests. After calibration: seven more first-attempt drafts per level on the Framework GPU, GLM restored. **Not authorised:** new network access, production changes, repair inference, pushing or merging.

## Results of the guest work, once `pve-test-vm` was back (2026-12-24)

The host had rebooted; both guests were stopped and both snapshots intact. Everything below was run in CT 924 or CT 921 (non-production), on copies of the original candidates, which were not modified.

### `PassThroughPattern`: what the daemon does (CT 924, daemon's own dump `acngtool cfgdump -c /etc/apt-cacher-ng` plus CONNECT probes to the cache on 127.0.0.1; the two default host names were mapped to the guest itself, so no outside address was touched)

| Variant | Effective setting | `passthrough-probe.invalid` | `bugs.debian.org` | `changelogs.ubuntu.com` |
|---|---|---|---|---|
| V0 line absent (the reference) | `^(bugs\.debian\.org\|changelogs\.ubuntu\.com):443$` (the built-in default) | 403 | **502 (not refused)** | **502 (not refused)** |
| V1 empty line in `acng.conf` (r1, r2) | empty | 403 | 403 | 403 |
| V2 empty line in `zz_debconf.conf`, `acng.conf` as shipped (r3) | empty | 403 | 403 | 403 |
| V3 `.*` (the `passthrough-open` control) | `.*` | 502 | 502 | 502 |
| V4 `^$` | `^$` | 403 | 403 | 403 |

- An empty directive **does** enforce "no pass-through", in either file. 403 is a refusal; 502 means the cache tried to forward the request.
- **The hand-written reference does not enforce it fully.** Deleting the line leaves the built-in default, which allows CONNECT to two named hosts on port 443. The current `no_passthrough` probe uses a host name the default also refuses, so it cannot see this, and the current `config` test treats the deleted line as correct.
  Drafts r1, r2 and r3 are stricter than the reference on this property.
- `zz_debconf.conf` says in its own header that manual changes there are overridden by the package's configuration scripts and suggests `zzz_override.conf` for permanent overrides, so r3's placement is fragile even though it passes today.
- The reference, unmodified, still passes all nine tests and `rotation` under evaluator version 1 (`runs/cal-l1-ref-2026-12-24`).

### The two investigations
- **`task-31-r2`.** Its own extra check "report page requires the admin login" failed with "Status code was 200 and not [401]". A copy with that task removed failed at the next extra check, "a wrong admin login is refused", for the same reason (the report page is public). A copy with both removed ran through all three deployments (`runs/inv-task31-r2-without-two-checks`):
  deployment 2 **changed 3 tasks** (steps 4b and 4c, and the restart handler) and the service's invocation id changed. So the idempotence defect is confirmed: step 4b deletes the `PassThroughPattern` line that step 4c wrote, every run. The draft also fails `config` (active empty line in `acng.conf`).
- **`task-32-r3`.** Confirmed in full (`runs/inv-task32-r3-mechanism`): the container's `POSTGRES_PASSWORD` equals the literal text `${AUTHENTIK_POSTGRES_PASSWORD}` (30 characters). Connecting over the Docker network, that literal text is accepted and the real synthetic password is rejected. A login from inside the container succeeds with either, because the image trusts localhost, so that probe says nothing about the password.

### Decision needed before recalibrating
Making the evaluator enforce the property means probing the two default hosts and reading the effective configuration, and **the reference then fails gate 1** until it writes an empty directive. The choice is recorded with the operator's answer in the next commit.

## Repair workflow: prepared in code, not run (2026-12-24)

Written and tested with stubs only. No model was asked anything, no GPU was used for it, and nothing was sent to the Framework.

- `harness/remote.py`: `make_remote_repairer` has the same signature and result as the local model step. It bundles the round's input (the candidate tree, `FEEDBACK.md`, `HISTORY.md`, and the instruction file if given), runs the same isolation check as the local loop on the bundle **before** sending anything, sends one tar over an ssh command the operator supplies, runs the step, and fetches one tar back.
  The archive reader refuses members outside the destination and anything that is not a plain file or folder. `RemoteSession` brings the Framework's model server up and always puts the previous model back, including when the start or the loop fails.
- `harness/repair_step.py` (Framework side): reads one round folder, calls `autorepair.make_model_repairer` against Gufo on the Framework's own loopback, writes `out/tree`, `out/info.json` and the session's small logs. It reads no guest address, key or credential.
- `harness/arms/repair-session.sh start|stop`: the same unload, 95 GiB check and Gufo flags as `arms/run.sh` (a test compares the flags), with the recorded pid and previous model kept for `stop`.
- `harness/autorepair.py`: `--remote-ssh '<ssh command>'` (with `--remote-base`) as an alternative to `--server`; exactly one of the two is required. The local path is unchanged.
- `test_remote.py`: 7 tests (round trip, nothing extra is sent, forbidden names stop the bundle before anything is sent, a failing step raises and fetches nothing, unsafe archive members are refused, the session always stops, same Gufo flags as the drafts). The existing 20 harness tests and 37 ladder tests pass.

**What no longer goes to the Framework:** guest addresses, keys, credentials, the evaluator, the references, the controls. **What does:** the candidate's files, the diagnostics text, the history text, the packet (built on the Framework from its own repository copy, as for the drafts).

### Decisions and approvals still open before a repair run
1. **GPU for repair inference.** Not approved. The loop needs Gufo up for its whole duration (about a minute to start, GLM unloaded, restored at the end).
2. **The ssh route.** The loop needs to run an ssh command to the Framework with the production-access wrapper, which requires an approval per task. Nothing new is opened, but each loop run needs its own approval.
3. **`--accommodate`.** `real_executor` passes it, which rewrites `pull: always` to `pull: never` in the run's copy of a candidate. The gate runs used it; the batch 1 scoring runs did not. For one comparison to be fair, repair rounds and first-attempt scoring must use the same setting. Decide, then apply it to both.
4. **Which drafts to repair**, how many rounds (the loop's `--budget`, default 5), and whether repaired results are reported apart from first attempts (they should be).
