# Overview: the critical infrastructure

The lab is a set of guests (LXC containers) on Proxmox nodes. Nine of them are critical: without them the rest cannot be built or reached. Everything else (security, monitoring, applications) depends on these and is out of scope here.

| Service | Kind | What it does |
|---|---|---|
| step-ca | certificate | Internal certificate authority; issues TLS certificates by ACME |
| openbao | secrets | The secrets store; every deploy reads its secrets from it and fails closed |
| technitium | dns | Authoritative DNS for the lab zone |
| apt-cacher | package-cache | Package cache; optional, with a direct-fetch fallback |
| proxy (Traefik) | ingress | Reverse proxy; also serves the registry's name |
| harbor | registry | Container registry and pull-through cache |
| authentik | sso | Single sign-on; can be attached later |
| graylog | logging | Log collection; can be attached later |
| ci-runner-01 | build | Scheduled jobs; needs nothing at build time |

How much each needs from the others is in [spec/services.pl](../spec/services.pl): `needs` means the consumer's deploy fails without it, `attached_later` means it is added on a later pass, `soft_need` means optional.

## Build order

1. step-ca
2. openbao
3. apt-cacher, technitium
4. authentik, ci-runner-01, graylog, harbor, proxy
5. second pass: registry pulls, ingress names and single sign-on are attached

The reasoning, and the two exceptions that make an order possible, are in [bootstrap.md](bootstrap.md).

## Guests

Each guest is described by a `stack.yaml` (name, address, zone, sizing, dependencies, what it provides), a deploy playbook, and flow records saying who may connect to it. Formats: [conventions.md](conventions.md).
