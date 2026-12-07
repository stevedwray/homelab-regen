# Task 4: keep secrets off GitHub

Produce the files that meet [spec/secrets.pl](../spec/secrets.pl) for this repository. A mock-up for review (`phase/2`).

## Produce

In `output/task-04/`:
- the hook and scanner configuration, any script it needs, and the ignore rules
- the one setup command for a new clone, as it would appear in the README
- a test for every `proves/2` case, using made-up values in a throwaway clone
- `GAPS.md` (see [process.md](process.md))

## Out of scope

- Installing hooks in this clone, or changing any file outside `output/task-04/`.
- Settings on GitHub itself.

## Done when

Every `check/3`, `check_rule/1` and `proves/2` fact is met, and `GAPS.md` lists every guess.
