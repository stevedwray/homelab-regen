# Level 1 gate calibration (2026-12-18)

Guest: CT 924 (`val-l1`), snapshot `clean-l1` restored before every run. No GPU, no production.

## Result: admitted
- Reference: passes all 9 tests after both deployments and `rotation` after pass 3; pass 2 changed 0 tasks; no state difference.
- Reference repeated 3 more times from a clean snapshot: identical results (rc 0, changed 0).
- 11 of 11 controls fail the tests they name, with no unrelated failures (declared consequences excepted).
- Judge output: `~/homelab-model-tests/ladder/gate-l1-judge.json`.

## Corrections (applied to every candidate; first runs archived)
1. **Evaluator defect, `no_extras`:** it counted containerd's random loopback port, which changes at every boot (baseline 40495, then 32973 / 37093), so a correct deployment failed. The test now ignores listeners owned by containerd. Any other new listener still fails. Whole gate rerun. Archive: `gate-l1-archive-before-noextras-fix/`.
2. **Control `data-dir-root`:** root:root stopped the service and hid `data_dir` behind five unrelated failures. Now root:apt-cacher-ng mode 0775 (service still works); fails `data_dir` alone.
3. **Control `changes-every-run`:** it wrote a bare number into a `.conf` file, which the service rejected. Now a comment line.
4. **Control `restarts-every-run`:** repeated restarts tripped systemd's start-rate limit and turned the defect into an outage. An 11 s pause was added before the restart.
5. **Declared consequences (judge only, no test change):** `no-login` and `wrong-password-accepted` also fail `rotation` (no valid password ever set); `no-restart-on-change` also fails `admin_login` after rotation (the stale service keeps the old login).
Archive of the redesigned controls' first runs: `gate-l1-archive-before-control-redesign/`.

## Open items for level 1
- The admin-action URL and the 403 on CONNECT were exercised by the reference and by `passthrough-open`; no further correction was needed.
- Documentation (updated 2026-12-19): the additions were loaded and embedded on 2026-12-19, and model-facing retrieval for level 1 is now **10 of 11** needs (it was 3 of 11 when this note was written).
  The need still missing is "admin login" (`AdminAuth`). Counts, hashes and checks: `corpus-2-record-2026-12-19.md`. Runs from now on are corpus 2.

## Evaluator version 2 (2026-12-24): `PassThroughPattern`

Guest: CT 924 (`val-l1`), snapshot `clean-l1` restored before every run. No GPU, no production. Evidence: the daemon's own effective-configuration dump (`/usr/lib/apt-cacher-ng/acngtool cfgdump -c /etc/apt-cacher-ng`) and CONNECT probes
through the cache on the guest; the numbers are in `calibration-plan-and-repair-design-2026-12-24.md`.

**What the specification requires** (`step(ladder_cache, 4, T)`, `docs/ladder/level-1.md`): "in /etc/apt-cacher-ng/acng.conf allow no HTTPS pass-through" and, as the property, that a client cannot tunnel a connection to a host on port 443 through the cache.
The file is named for step 4; no form of the directive is.

**Two defects found in version 1, corrected for every candidate:**
1. **`config` over-reached.** It failed any active `PassThroughPattern` line in `acng.conf`. An empty directive (`PassThroughPattern:`) refuses every CONNECT, in `acng.conf` or in any later file, so failing it was a rule about form. It now reads the daemon's effective configuration
   (all files, in the daemon's own load order) and requires the same `Proxy` value and a `PassThroughPattern` that permits no host on 443 (empty counts). The textual rule on the `Proxy:` line in `acng.conf` is kept, because the specification names that file and value.
2. **`no_passthrough` and the reference missed a real hole.** Version 1 probed one arbitrary host name, which the daemon refuses whatever the setting. The hand-written reference deleted the line, which leaves the daemon's built-in default
   (`^(bugs\.debian\.org|changelogs\.ubuntu\.com):443$`) in force, so CONNECT to those two hosts on 443 was not refused (502, not 403). The test now probes the arbitrary host and both default hosts, and the **reference was corrected** to write an empty directive.
   The old behaviour is kept as the control `passthrough-default`.

**Controls:** 13 now (was 11): `passthrough-open` is anchored on the new reference line; `passthrough-default` is new (fails `no_passthrough` and `config`); `empty-directive-in-override-file` is new and legitimate (the empty directive in a later file) and must fail nothing.
**Tests of the tests:** the simulated guest models the effective configuration and the per-host probe; new defects `default_passthrough`, `override_elsewhere`, `proxy_overridden_elsewhere`, and legitimate forms `empty_directive` and `matches_nothing` (must pass everything); an unreadable effective configuration is `blocked`, never a pass.

**Gates rerun on the real guest, evaluator version 2** (`ladder.gates judge 1`): the reference passes every test after both deployments and `rotation` after pass 3, pass 2 changed 0 tasks, no state difference; **13 of 13 controls** fail exactly the tests they name (declared consequences as before) or, for the legitimate control, fail nothing.
The version 1 gate runs are archived at `~/homelab-model-tests/validation/runs/gate-l1-archive-evaluator-v1-2026-12-24/`. The level 2 tests were not changed by this; the shared version number moved to 2 and level 2's earlier results (version 1) stand for identical tests.

**Batch 1 level 1 drafts, rescored under version 2** (`b1v2-task31-r{1,2,3}-{a,b}`, same candidates, unmodified): r1 and r3 pass every test on every deployment and the second deployment changed 0 tasks. r2 still fails deployment 1 at its own extra check and its tests all pass after that deployment.
The version 1 results are kept as recorded in `batch1-guest-results-2026-12-24.md`.
