# A parallel lab: what is supplied and what is generated

The target is a second environment built next to production (it may share the same VLANs and router). It must not inherit production's identity.

| Item | Kind | Rule |
|---|---|---|
| Root CA | generated | step-ca makes its own root on a clean host (`step ca init`). The root key and its password are created by the new lab and belong to its kit. Production's root certificate is never used as the new CA's own, and the new lab's root is never written over it. One accepted exception (`accepted/3`): a guest built inside the existing lab may be given the existing root as ordinary trust by the base role. The new root certificate is a **per-environment output**, written to its own file, and then distributed to every guest that is to trust the new CA |
| Bootstrap kit | input | The new lab's own tokens, passwords and recovery key. Nothing from production's kit is reused. Two CAs must never share a key password: each guest reads its own variables (`secret_variable/3`), never another CA's |
| Public domain | input | Supplied by the operator. Never default to a production name: a missing value must fail, not fall back |
| Addresses, names, ids | input | Supplied in `spec/environment/<service>.pl`: a free address on the zone, a hostname, a guest id. A guest id, address and name must not collide with a production guest |

## Why sharing the VLANs is acceptable

A CA is separated by its own key, not by the network. A client trusts a CA only if it has that CA's root certificate, and clients read the CA's address from their own configuration, so production does not start using the new CA by accident.

## Things to avoid

- A certificate name that equals the production CA's name. The name in the CA's own certificate must come from a variable.
- Any plays that enrol the guest in production's security or monitoring services (vulnerability scanner account, agent enrolment). They are out of scope.
- Writing the new root certificate to the file production uses as its trust anchor.
- Letting a missing environment value fall back to a production default.
