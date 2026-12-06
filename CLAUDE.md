# Working in this repo

This repository is the specification of a homelab's critical infrastructure, in Prolog. **The spec is the authority.** There is no infrastructure code here.

- Answer questions about the design by querying the spec (`./ask.sh '<goal>'`, see README.md), not from memory or by reading prose alone. Say which query gave the answer.
- If the spec cannot answer something, say so. Do not guess a value and present it as fact.
- To change the design, change the facts or rules in `spec/`, then run `python3 -m unittest test_spec`. Ask before changing what a service needs or what a bootstrap exception breaks.
- To produce code from the spec, follow docs/process.md: output goes in a separate directory with a `GAPS.md`.
- Never write secrets, or any other environment's addresses, domain or root certificate, into this repo.
