# Working in this repo

This repository is the specification of a homelab's critical infrastructure, in Prolog. **The spec is the authority.** There is no infrastructure code here.

- Answer questions about the design by querying the spec (`./ask.sh '<goal>'`, see README.md), not from memory or by reading prose alone. Say which query gave the answer.
- **Split every answer about the lab into two labelled parts:**
  - **From the spec:** only what a query returned or a fact states, each with the query you ran (for example `./ask.sh 'blocked_without(step_ca, C)'`).
  - **Not from the spec:** general knowledge, inference or assumption. Write "nothing" if there is none.
  A sentence that mixes the two is split. Before saying the spec does not record something, search the facts for it, including the text of `step/3`, `caution/2` and `smoke_test/2`.
- If the spec cannot answer something, say so. Do not guess a value and present it as fact.
- To change the design, change the facts or rules in `spec/`, then run `python3 -m unittest test_spec`. Ask before changing what a service needs or what a bootstrap exception breaks.
- `spec/design.pl` holds requirements and settled decisions. Code must follow them; query them before designing anything (`./ask.sh 'decision(D, What)'`).
- To produce code from the spec, follow docs/process.md: output goes in `output/task-NN/` (git-ignored) with a `GAPS.md`. Do not read another task's or an earlier attempt's output.
- Never write secrets, or any other environment's addresses, domain or root certificate, into this repo.
