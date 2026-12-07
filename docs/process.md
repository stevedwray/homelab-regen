# The test: how it is run

Two parties, kept apart on purpose.

- **The builder** works in a fresh editor window that has **only this repository**. It must not open, read or ask for the lab's own repository, its `.env` files, or any live system. It produces code in `output/task-NN/` inside this repository (git-ignored, so the repository stays spec and documentation only), and does not read an earlier attempt there.
- **The reviewer** (Claude, in the lab repository) never writes the builder's code. It takes the builder's output and judges it against this spec, the lab's real repository and the live environment.

## Running a builder from a packet

`python3 packet.py <task> --workspace <new folder>` makes a folder holding only `PACKET.md` and the empty output folder. Open the builder there with the prompt it prints. Then run the `check.py` line it prints and give the builder the `FAIL` lines once to fix; record both results. The builder is never given the checker.

## What the builder hands back

1. The output tree, laid out as in [conventions.md](conventions.md).
2. `GAPS.md`: every place the spec, docs or conventions did not tell you something and you had to guess, with the guess. An honest, long `GAPS.md` is the most valuable result. Do not fill gaps silently, and do not invent values that look like facts.
3. A short note of anything you decided not to do and why.

## Rules for the builder

- **Nothing is applied or run against any real system.** Syntax checks and `plan`-style dry runs on files only.
- **Never write production's identity into the output**: its root certificate, domain, addresses, passwords, tokens. The values for the new guest are in `spec/environment/<service>.pl`. Anything else you need and cannot find is a gap.
- No secret value goes into any file. Secrets are read from the environment at run time.
- Where the spec says a thing is carried from the target repository (a role, a template), reference it by name and its interface. Do not rewrite it.

## What the reviewer does with the result

See [acceptance.md](acceptance.md). The result also feeds back: each gap becomes a change to the spec or the docs.
