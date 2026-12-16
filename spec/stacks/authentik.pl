% Single sign-on (Authentik) with its LDAP outpost. This file is the authority for authentik.

runs_as(authentik, docker_compose).
size(authentik, cores, 2).
size(authentik, memory, 3072).
size(authentik, swap, 1024).
size(authentik, rootfs_size, 8).
property(authentik, storage_profile, 'platform-default').
property(authentik, deployment_tier, platform).
property(authentik, portainer_agent, false).
zone(authentik, mgmt_seg).
depends_on(authentik, step_ca).
depends_on(authentik, apt_cacher).
depends_on(authentik, technitium).
provides(authentik, 'authentik-https-standard', 443, tcp).
provides(authentik, 'authentik-https', 9443, tcp).
provides(authentik, 'authentik-ldaps', 6636, tcp).
tag(authentik, authentik).
tag(authentik, identity).
tag(authentik, docker).
docker_volume(authentik, '22G', include).

% public sources on the first pass (exception e2)
image(authentik, 'ghcr.io/goauthentik/server:2026.8.5').
image(authentik, 'ghcr.io/goauthentik/ldap:2026.8.5').
image(authentik, 'docker.io/library/postgres:16-alpine').
image(authentik, 'docker.io/library/redis:alpine').
image(authentik, 'docker.io/library/nginx:1.30-alpine').

requires_secret(authentik, secret_key, 'signs sessions; changing it later logs everyone out').
requires_secret(authentik, db_password, 'its database').
requires_secret(authentik, bootstrap_password, 'the built-in administrator, set on first start only').
requires_secret(authentik, api_token, 'the built-in administrator\'s API token, set on first start only').
requires_secret(authentik, operator_password, 'the operator\'s own account').
requires_secret(authentik, ldap_password, 'the account the log server searches the directory with').
requires_secret(authentik, ca_provisioner_password, 'to issue the certificate from the new CA').

requires_secret(authentik, openbao_client_secret, 'the secrets store\'s sign-on application, second pass').
requires_secret(authentik, registry_client_secret, 'the registry\'s sign-on application, second pass').

step(authentik, 1, 'wait for the guest to accept a connection, then gather facts; fail first, before any role, if certs/homelab-root.pve-lab.crt is missing from the repository').
step(authentik, 2, 'assert every secret is non-empty before anything is written').
step(authentik, 3, 'apply the base role, then the Docker base role with setting/3; retire the container-management agent with its role; set the outbound proxy of the container runtime (proxy_use/3, container_runtime)').
step(authentik, 4, 'when a database container is already running and an image version is about to change: dump the database to a root-only directory, prove the dump lists with pg_restore, keep the newest 5; stop if that fails').
step(authentik, 5, 'apply the certificate role against the new CA: key group 1000 (the application\'s worker must read it), extra names 127.0.0.1, localhost; renewal restarts the nginx and ldap containers; downloads go through the outbound proxy (proxy_use/3, downloads)').
step(authentik, 6, 'write /opt/authentik-stack/.env (0600, no_log): AUTHENTIK_SECRET_KEY, AUTHENTIK_POSTGRES_PASSWORD, AUTHENTIK_BOOTSTRAP_PASSWORD, AUTHENTIK_BOOTSTRAP_TOKEN, and an empty .ldap-outpost.env (0600) if missing').
step(authentik, 7, 'write docker-compose.yml: postgresql (user and database authentik); redis as user 999:1000 with `redis-server --save 60 1`; server and worker (same image, same environment: redis and database hosts, passwords, secret key, update check off) sharing media and templates volumes; the server also receives the bootstrap password and token that step 6 wrote to .env, or no administrator API token exists; nginx publishing 443 and 9443 with TLS to http://server:9000, passing WebSocket upgrades, Host and X-Forwarded-Proto https; ldap publishing only 6636. The server publishes no plain HTTP port. The certificate directory is the one the certificate role writes (its tls.crt and tls.key, see role_output/3): mounted read-only into the worker as /certs/lab-ldap it is imported as the keypair of that name, and mounted into nginx it serves TLS; nothing needs copying').
step(authentik, 8, 'validate, start, and wait for /-/health/live/ and /-/health/ready/ through nginx, verified against the new root').
step(authentik, 9, 'through the API with the token (no_log), creating only what is missing: the operator user and its password, group homelab-admins containing it').
step(authentik, 10, 'through the API: an LDAP provider using the lab-ldap keypair, its bind flow (identification, password, login stages), an application for it, a service user ldapservice with a role granting search of the full directory on that provider, and an LDAP outpost; write the outpost token to .ldap-outpost.env (0600, no_log), recreate the ldap container and wait until it is healthy').
step(authentik, 11, 'last: apply the unattended_upgrades role').

uses_role(authentik, lxc_base).
uses_role(authentik, docker_base).
uses_role(authentik, portainer_agent_retire).
uses_role(authentik, lxc_tls).
uses_role(authentik, unattended_upgrades).
template_provides(authentik, 'the container runtime with its compose plugin').
setting(authentik, monitoring_enabled, false).
setting(authentik, docker_base_manage_daemon_json, true).
setting(authentik, docker_base_log_driver, local).
setting(authentik, lxc_tls_step_ca_ip, 'the address of the new CA').
setting(authentik, lxc_tls_step_ca_provisioner, 'homelab-admin').
setting(authentik, lxc_tls_step_ca_provisioner_password, 'from this service\'s secret_variable').
setting(authentik, lxc_tls_root_cert, '/usr/local/share/ca-certificates/homelab-root.crt').

excludes(authentik, 'serving plain HTTP on the network, or falling back to it when there is no certificate').
excludes(authentik, 'container metrics, the Docker API proxy and a metrics port').
excludes(authentik, 'enrolment in vulnerability scanning').
excludes(authentik, 'enrolment as a security agent').
excludes(authentik, 'enrolment in monitoring services').

smoke_test(authentik, 'GET https://$LAB_IP_AUTHENTIK_2/-/health/ready/ with --cacert $REPO_ROOT/certs/homelab-root.pve-lab.crt; require success; use no other variables').

caution(authentik, 'bootstrap password and token apply only to an empty database').
caution(authentik, 'an upgrade migrates the database and cannot be undone without the dump').
caution(authentik, 'a broken sign-on blocks the logins of everything attached to it: keep the local administrators').

% container_setting(Service, ImagePart, Name): the containers whose image holds ImagePart must receive Name. These are
% the SOFTWARE'S OWN setting names (upstream's compose file and docs), fed from this guest's secret_variable/3 values.
% They are not deployment inputs: forbidden_variable/2 is about what a deploy reads from its environment.
container_setting(authentik, 'goauthentik/server', 'AUTHENTIK_SECRET_KEY').
container_setting(authentik, 'goauthentik/server', 'AUTHENTIK_POSTGRESQL__PASSWORD').
container_setting(authentik, 'goauthentik/server', 'AUTHENTIK_BOOTSTRAP_PASSWORD').
container_setting(authentik, 'goauthentik/server', 'AUTHENTIK_BOOTSTRAP_TOKEN').
container_setting(authentik, postgres, 'POSTGRES_PASSWORD').

% software_setting(Service, Name): names the software or step 6 requires in the files the guest reads. Writing them is
% correct; taking them from the DEPLOY environment is not (forbidden_variable/2 lists the existing lab's same names).
software_setting(authentik, N) :- container_setting(authentik, _, N).
software_setting(authentik, 'AUTHENTIK_POSTGRES_PASSWORD').     % step 6
software_setting(authentik, 'AUTHENTIK_BOOTSTRAP_PASSWORD').    % step 6
software_setting(authentik, 'AUTHENTIK_BOOTSTRAP_TOKEN').       % step 6
