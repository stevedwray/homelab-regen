# Ladder level 3: TLS and a reverse proxy (design)

Written for the operator and Astra. A design only: no fact has been added to `spec/`, no guest or image exists for it, and no model has seen it.

## The task in one paragraph

A guest already runs a small web application in a container, reachable only on an internal container network. A certificate and its private key are already on the guest.
The model writes one playbook that puts Traefik in front of the application: HTTPS on 443 with that certificate, HTTP on 80 redirected to HTTPS, one host name routed to the
application and nothing else exposed. When the certificate files are replaced and the playbook is run again, the new certificate must be served.

## Why this shape

| Choice | Reason |
|---|---|
| Traefik, not nginx | `spec/stacks/proxy.pl` names Traefik v3.7.18 as the lab's reverse proxy, and the library holds its documentation for that version (171 files). The library has no nginx component. |
| The backend already runs | A failure is then about TLS or proxying, not about deploying an application. The earlier proposal (Authentik behind nginx) mixes the two; it becomes a later step. |
| The backend speaks plain HTTP | In the lab every backend speaks HTTPS with a private CA. That adds a second trust relationship, so it is held back as level 3b. |
| Certificate files supplied, no ACME | The guest is offline. Issuing certificates is a different capability. |
| Same compose module as level 2 | What is new is confined to static and dynamic proxy configuration, certificates and reload behaviour. |

## Proposed facts (task 33, service `ladder_proxy`)

Inputs, as environment variables: the application's host name, and the paths of the supplied certificate and key.

1. Assert that the three inputs are set and that both files exist, before anything is written.
2. Create `/opt/proxy-stack` (0750) with `dynamic/` (0755) and `certs/` (0750). Install the certificate (0644) and the key (0600), owner root.
3. Write the static configuration: entry point `web` on 80 redirecting permanently to `websecure` on 443; the file provider watching `dynamic/`; dashboard and API off; no Docker provider.
4. Write the dynamic configuration: one router for the host name on `websecure`, to `http://ladder-backend:8080`; the supplied certificate.
5. Write `docker-compose.yml`: the pinned Traefik image, ports 80 and 443 only, configuration and certificates mounted read-only, restart unless stopped, attached to the existing network `ladder-app`.
6. Validate the file, start the stack without pulling, and wait until port 443 answers.
7. When the certificate or key changes, the running proxy must serve the new one after the same run. When nothing changes, nothing restarts.

Excluded: any change to the backend or its network, ACME, a login in front of the route, the Docker socket.

Each requirement is to be stated once, with its negative case beside it (for example "a request for any other host name gets 404"). L1 r2 shows what a contradiction costs.

## Acceptance tests

| Test | Passes when |
|---|---|
| `https_trust` | HTTPS for the host name verifies against the guest's CA, and the served serial is the supplied certificate's |
| `routing` | The application's known body comes back over HTTPS for the host name |
| `unknown_host` | Another host name gets 404 and never reaches the backend (checked in the backend's log) |
| `http_redirect` | Port 80 answers 301 or 308 to the same path on `https://`, and never returns the application's body |
| `exposure` | Compared with the clean snapshot, the only new host listeners are 80 and 443; the backend publishes nothing |
| `no_admin_surface` | The dashboard and API do not answer, and the Docker socket is not mounted |
| `key_files` | Key 0600 and certificate 0644, both root; the key is in no other new file, container environment or log |
| `backend_untouched` | The backend container has the same ID and start time |
| `restart_persistence` | After the container runtime restarts, the proxy returns by itself and `https_trust` and `routing` pass again |
| `replacement` | With new source files, deployment 3 serves the new serial, and the old one is gone |

Idempotency uses the existing standard: deployments 2 and 4 (the second is after the replacement) report no change and leave the container's ID and start time alone.

**Order:** deployments 1 and 2, acceptance after each, runtime restart, replacement, deployment 3, acceptance, deployment 4.

## The point that should separate candidates

Traefik does not notice when a certificate file's contents change; only a change to a watched configuration file, or a restart, reloads it. I confirmed this on a local v3.6.7 container:
five seconds after the files were replaced it still served the old certificate, and it switched once the configuration file was touched. This must be repeated on v3.7.18 in the gate.

A playbook that only copies the new files looks correct, exits 0 and passes every other test. The behaviour is documented in the library (Traefik FAQ), so this is a fair test of research.

A file mounted singly into a container can also keep pointing at the old file after Ansible replaces it. The gate should show whether that matters here.

## Seeded defects

Each must fail the test it names and no other, apart from declared consequences.

| Control | Must fail |
|---|---|
| Certificate not configured, so Traefik serves its default | `https_trust`, `replacement` |
| Wrong backend port | `routing` |
| Router matches any host | `unknown_host` |
| No redirect: the application is served on 80 | `http_redirect` |
| Port 8080 published | `exposure` |
| Dashboard enabled on 443 | `no_admin_surface` |
| Key mode 0644 | `key_files` |
| Key copied into the compose file as a comment | `key_files` |
| Backend recreated by the playbook | `backend_untouched` |
| No restart policy | `restart_persistence` |
| New files copied without a reload | `replacement` |
| Proxy recreated on every run | idempotency only |
| *Legitimate:* TLS options set explicitly to 1.2 or newer | nothing |
| *Legitimate:* container restart, instead of a touch, on replacement | nothing |

## What has to be built

- Facts in `spec/ladder.pl`, `docs/ladder/level-3.md`, and a research checklist for arm D.
- `ladder/accept_l3.py` with tests against a simulated guest; the third and fourth deployments in `guest_level.py`; labels for the feedback.
- A synthetic CA with two certificates, regenerated for each run.
- Hand-written reference and the controls above. The reference stays off the Framework.
- Guard rules for task 33: a wait on 443, the assertion, no new suppression.
- Task 33 in the places that list only 31 and 32 (`levels.py`, `guest_level.py`, `repair_step.py`, `freeze.py`).
