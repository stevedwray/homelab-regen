# Task 9: single sign-on

Produce the files for single sign-on on the new server. A mock-up for review (`phase/2`).

Inputs: [spec/stacks/authentik.pl](../spec/stacks/authentik.pl), [spec/environment/authentik.pl](../spec/environment/authentik.pl), [spec/roles.pl](../spec/roles.pl), [spec/design.pl](../spec/design.pl), [conventions.md](conventions.md). Query them with `./ask.sh '<goal>'`.

## Produce

In `output/task-09/`:
- every file [conventions.md](conventions.md) lists for the guest, including flow records for every `flow_in/4` that names it as destination or source
- the additions for `wiring/3`
- a runbook for any `operator_step/2`
- `GAPS.md` (see [process.md](process.md)), including every `open/1` item that concerns this guest

## Out of scope

- Applying anything, or running anything against a real system.
- Everything in `excludes/2`.

## Done when

The output satisfies [acceptance.md](acceptance.md), every `step/3` is in the playbook and every `setting/3` is set.
