# Task 13: log forwarding (second pass)

Produce the changes that make the new lab's guests and node send their logs to the new log server. A mock-up for review (`phase/2`).

Inputs: [spec/logging.pl](../spec/logging.pl), [spec/network.pl](../spec/network.pl), [spec/roles.pl](../spec/roles.pl), [spec/environment/graylog.pl](../spec/environment/graylog.pl), [conventions.md](conventions.md). Query them with `./ask.sh '<goal>'`.

## Produce

In `output/task-13/`:
- for every `log_source/3`, the playbook tasks or configuration file that implements it
- the connection records for the log connections in `flow_in/4`
- a runbook: the order of the re-runs, and how to check that each source arrives
- `GAPS.md` (see [process.md](process.md))

## Out of scope

- Applying anything, or running anything against a real system.
- Streams, pipelines, dashboards and alerts.

## Done when

Every `log_source/3` is implemented, every `log_rule/1` holds, and the output satisfies [acceptance.md](acceptance.md).
