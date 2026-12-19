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
