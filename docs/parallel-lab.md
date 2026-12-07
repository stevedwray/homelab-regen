# A parallel lab: what is supplied and what is generated

The target is a second, **standalone** environment on its own server, sharing the existing VLANs and router. It must work with the existing lab switched off, and must not inherit that lab's identity.

| Item | Kind | Rule |
|---|---|---|
| Root CA | generated | step-ca makes its own root on a clean host (`step ca init`). The root key and its password are created by the new lab and belong to its kit. Production's root certificate is never used as the new CA's own, and the new lab's root is never written over it. The new root certificate is a **per-environment output**, written to `certs/homelab-root.<node>.crt`; the base role installs that file on every later guest. If it is missing the role silently installs the existing root, so later guests check for it first. One accepted exception (`accepted/3`): the new CA guest's own first build |
| Bootstrap kit | input | The new lab's own tokens, passwords and recovery key. Nothing from production's kit is reused. Two CAs must never share a key password: each guest reads its own variables (`secret_variable/3`), never another CA's |
| Public domain | input | Supplied by the operator. Never default to a production name: a missing value must fail, not fall back |
| Addresses, names, ids | input | Supplied in `spec/environment/<service>.pl`: a free address on the zone, a hostname, a guest id. A guest id, address and name must not collide with a production guest |

## Why sharing the VLANs is acceptable

A CA is separated by its own key, not by the network. A client trusts a CA only if it has that CA's root certificate, and clients read the CA's address from their own configuration, so production does not start using the new CA by accident.

## Things to avoid

- Using any service of the existing lab: DNS server, package cache, CA, secrets store, registry, logging (`borrowed/3`; `check.py` looks for their variable names in output).
- A certificate name that equals the production CA's name. The name in the CA's own certificate must come from a variable.
- Any plays that enrol the guest in production's security or monitoring services (vulnerability scanner account, agent enrolment). They are out of scope.
- Writing the new root certificate to the file production uses as its trust anchor.
- Letting a missing environment value fall back to a production default.
