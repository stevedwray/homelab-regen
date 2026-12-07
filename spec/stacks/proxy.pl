% The reverse proxy (Traefik in a container): the browser entry point, with public certificates. This file is the authority for proxy.
% Decisions by the operator, 2026-12-08: Let's Encrypt under pve-lab's own public name; name supplied at deploy time.

runs_as(proxy, docker_compose).
size(proxy, cores, 1).
size(proxy, memory, 1024).
size(proxy, swap, 512).
size(proxy, rootfs_size, 8).
property(proxy, storage_profile, 'platform-default').
property(proxy, deployment_tier, platform).
property(proxy, portainer_agent, false).
zone(proxy, edge_seg).
depends_on(proxy, step_ca).
depends_on(proxy, apt_cacher).
depends_on(proxy, technitium).
provides(proxy, 'proxy-http', 80, tcp).
provides(proxy, 'proxy-https', 443, tcp).
tag(proxy, traefik).
tag(proxy, proxy).
tag(proxy, docker).
docker_volume(proxy, '7G', include).
data_volume(proxy, 'proxy-certs', '/opt/proxy-stack/certs', '1G', include).
image(proxy, 'docker.io/library/traefik:v3.7.18').   % public source on the first pass (exception e2)

requires_secret(proxy, dns_api_token, 'Cloudflare token limited to editing DNS in the one zone, for the certificate challenge').
requires_secret(proxy, dns_server_password, 'the new DNS server\'s admin password, to publish the names').

step(proxy, 1, 'wait for the guest to accept a connection, then gather facts; fail first, before any role, if certs/homelab-root.pve-lab.crt is missing from the repository').
step(proxy, 2, 'assert every secret and every value(proxy, _variable, _) environment value is non-empty before anything is written; no default for any of them').
step(proxy, 3, 'apply the base role, then the Docker base role with setting/3; retire the container-management agent with its role; set the outbound proxy of the container runtime (proxy_use/3, container_runtime)').
step(proxy, 4, 'create /opt/proxy-stack (0750), dynamic/ (0755), certs/ (0750), certs/letsencrypt/ (0700) and an empty certs/letsencrypt/acme.json (0600, never overwritten)').
step(proxy, 5, 'write .env (0600, no_log) holding CF_DNS_API_TOKEN, the name Traefik reads, filled from this service\'s secret_variable').
step(proxy, 6, 'build certs/combined-ca.crt: the system CA bundle followed by /usr/local/share/ca-certificates/homelab-root.crt (the new root), so backends with the lab\'s own certificates are verified').
step(proxy, 7, 'write traefik.yml: dashboard off; entry points web :80 redirecting to websecure :443, both with underscoreHeadersStrategy reject; serversTransport rootCAs the combined bundle; one resolver letsencrypt with a Cloudflare DNS challenge using resolvers 1.1.1.1:53 and 8.8.8.8:53, its caServer and email from value(proxy, acme_directory_variable, _) and value(proxy, acme_email_variable, _), storage /certs/letsencrypt/acme.json; file provider watching dynamic/; no Docker provider and no Docker socket mount').
step(proxy, 8, 'write dynamic/routes.yml: for each route/4 whose backend guest has an address, a router Host(`<label>.<public domain>`) on websecure with certResolver letsencrypt, to https://<backend address>:<port>').
step(proxy, 9, 'write docker-compose.yml (image/2, restart unless-stopped, ports 80 and 443, container logs through the runtime\'s default driver), validate it, start it, recreate it when configuration it only reads at start has changed; the container gets its outbound proxy (proxy_use/3, application)').
step(proxy, 10, 'with the DNS server\'s admin password, log in to its API and ensure the public domain zone exists (technitium_zone) with one A record per route/4 label pointing at the proxy (technitium_dns_record, ptr false)').
step(proxy, 11, 'last: apply the unattended_upgrades role').

% route(proxy, Label, Backend service, Port): all backends speak HTTPS with a certificate from the new CA.
route(proxy, vault, openbao, 8200).
route(proxy, registry, harbor, 443).
route(proxy, auth, authentik, 443).
route(proxy, logs, graylog, 9000).

uses_role(proxy, lxc_base).
uses_role(proxy, docker_base).
uses_role(proxy, portainer_agent_retire).
uses_role(proxy, technitium_zone).
uses_role(proxy, technitium_dns_record).
uses_role(proxy, unattended_upgrades).
template_provides(proxy, 'the container runtime with its compose plugin').
setting(proxy, monitoring_enabled, false).
setting(proxy, docker_base_manage_daemon_json, true).
setting(proxy, docker_base_log_driver, local).

% operator_step(Service, What): outside the deploy; goes in the runbook.
operator_step(proxy, 'create the Cloudflare token for this zone only and add it to the bootstrap note and the store').
operator_step(proxy, 'on the router, forward queries for the public domain to the new DNS server (a router change: operator approval). Until then no guest or browser can resolve the names').

excludes(proxy, 'the sign-on middleware in front of routes (added on the second pass, with sign-on)').
excludes(proxy, 'static asset and recovery pages').
excludes(proxy, 'container metrics, the Docker API proxy, and a metrics entry point').
excludes(proxy, 'enrolment in vulnerability scanning').
excludes(proxy, 'enrolment as a security agent').
excludes(proxy, 'enrolment in monitoring services').

smoke_test(proxy, 'curl https://vault.$LAB_PUBLIC_DOMAIN_2/v1/sys/health with --resolve to $LAB_IP_PROXY_2 and the system CAs (or the staging root when the staging directory is used); require a success status, not just a certificate; use no other variables').

caution(proxy, 'Let\'s Encrypt rate limits: use the staging directory until the deploy works, then switch').
caution(proxy, 'the public domain, the contact email and the token are the new lab\'s own and never written into the repository').
caution(proxy, 'acme.json holds private keys: it stays on the data volume, never in Git').
