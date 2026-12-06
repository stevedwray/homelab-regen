# Bootstrap order

Built from a clean environment, the nine services need each other: **harbor, openbao, proxy, step-ca and technitium form a cycle.**
- Every deploy reads secrets from openbao (hard).
- openbao and every guest with TLS need a certificate from step-ca (hard).
- step-ca and every guest need name resolution from technitium (hard), except that step-ca's own playbook has a temporary public resolver for its downloads and points at technitium only at the end.
- Every container image is pulled through harbor's name, which only proxy serves, and a pull by harbor's IP always fails (hard). So images need harbor, proxy and technitium.

## The two exceptions that break it

- **e1, seed secrets.** openbao is initialised from the new environment's own bootstrap kit (see [parallel-lab.md](parallel-lab.md)), and step-ca takes its passwords from that kit, not from openbao. step-ca makes its own new root CA on a clean host.
- **e2, temporary image source.** The first pass pulls the few images it needs (technitium, then proxy's own Traefik) from a temporary source: pre-loaded under the same name, or a temporary registry. The permanent registry is built later and the guests re-pull through it. step-ca, openbao and apt-cacher run no containers.

After the first pass, a second pass attaches: registry pulls through the permanent harbor, the proxy's routes and DNS names, and single sign-on.

## Not exceptions

Logging and single sign-on are `late`: a guest comes up without them and they are attached afterwards. apt-cacher is `soft`: the base role falls back to a direct fetch.
