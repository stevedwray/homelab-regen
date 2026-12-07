% The container registry (Harbor) with pull-through caches. This file is the authority for harbor.

runs_as(harbor, docker_compose).   % managed by the upstream installer, not a hand-written compose file
size(harbor, cores, 4).
size(harbor, memory, 2048).
size(harbor, swap, 2048).
size(harbor, rootfs_size, 16).
property(harbor, storage_profile, 'platform-default').
property(harbor, deployment_tier, platform).
property(harbor, portainer_agent, false).
zone(harbor, infra_seg).
depends_on(harbor, step_ca).
depends_on(harbor, apt_cacher).
depends_on(harbor, technitium).
provides(harbor, 'registry-http', 80, tcp).
provides(harbor, 'registry-https', 443, tcp).
tag(harbor, harbor).
tag(harbor, registry).
tag(harbor, docker).
docker_volume(harbor, '22G', include).
data_volume(harbor, 'harbor-data', '/var/lib/harbor', '80G', include).

requires_secret(harbor, admin_password, 'the registry administrator').
requires_secret(harbor, db_password, 'its database').
requires_secret(harbor, breakglass_password, 'a second local administrator').
requires_secret(harbor, ca_provisioner_password, 'to issue the registry\'s own certificate from the new CA').

requires_secret(harbor, oidc_client_secret, 'its sign-on application, second pass').

step(harbor, 1, 'wait for the guest to accept a connection, then gather facts; fail first, before any role, if certs/homelab-root.pve-lab.crt is missing from the repository').
step(harbor, 2, 'assert every secret and the public domain are non-empty before anything is written').
step(harbor, 3, 'apply the base role, then the Docker base role with setting/3; retire the container-management agent with its role; set the outbound proxy of the container runtime (proxy_use/3, container_runtime)').
step(harbor, 4, 'apply the certificate role against the new CA (key owned by root; extra names 127.0.0.1, localhost, registry.<public domain>), with a renewal command that re-runs the installer\'s prepare and restarts only its nginx container; downloads go through the outbound proxy (proxy_use/3, downloads)').
step(harbor, 5, 'apply harbor_installer with hostname registry.<public domain>, external URL https://registry.<public domain>, TLS on, and the secrets set explicitly; downloads go through the outbound proxy (proxy_use/3, downloads); set the proxy values of the registry itself (proxy_use/3, application)').
step(harbor, 6, 'apply harbor_postconfigure with every input in role_input/4 set explicitly: CA file the new root in the repository, single sign-on off, no CVE allowlists, scan check pulling from https://<guest address>').
step(harbor, 7, 'last: apply the unattended_upgrades role').

uses_role(harbor, lxc_base).
uses_role(harbor, docker_base).
uses_role(harbor, portainer_agent_retire).
uses_role(harbor, lxc_tls).
uses_role(harbor, harbor_installer).
uses_role(harbor, harbor_postconfigure).
uses_role(harbor, unattended_upgrades).
template_provides(harbor, 'the container runtime with its compose plugin').
setting(harbor, monitoring_enabled, false).
setting(harbor, docker_base_manage_daemon_json, true).
setting(harbor, docker_base_log_driver, local).
setting(harbor, lxc_tls_step_ca_ip, 'the address of the new CA').
setting(harbor, lxc_tls_step_ca_provisioner, 'homelab-admin').
setting(harbor, lxc_tls_step_ca_provisioner_password, 'from this service\'s secret_variable').
setting(harbor, lxc_tls_root_cert, '/usr/local/share/ca-certificates/homelab-root.crt').
setting(harbor, harbor_installer_admin_password, 'from this service\'s secret_variable').
setting(harbor, harbor_installer_db_password, 'from this service\'s secret_variable').
setting(harbor, harbor_postconfigure_proxy_registries, [registry(ghcr, 'https://ghcr.io')]).   % a list of {name, url}; the Docker Hub project is separate
setting(harbor, harbor_postconfigure_oidc_requested, true).   % on BOTH passes: any local user besides the built-in admin blocks the later switch to sign-on
setting(harbor, harbor_postconfigure_admin_password, 'from this service\'s secret_variable').
setting(harbor, harbor_postconfigure_breakglass_password, 'from this service\'s secret_variable').
setting(harbor, harbor_postconfigure_breakglass_username, breakglass).
setting(harbor, harbor_postconfigure_verify_scan_smoke_registry_url, 'https://<guest address>').
setting(harbor, harbor_postconfigure_steve_username, operator).
setting(harbor, harbor_postconfigure_steve_email, '').

excludes(harbor, 'single sign-on (second pass, with sign-on)').
excludes(harbor, 'container metrics, the Docker API proxy and sending scan findings to a search server').
excludes(harbor, 'enrolment in vulnerability scanning').
excludes(harbor, 'enrolment as a security agent').
excludes(harbor, 'enrolment in monitoring services').

smoke_test(harbor, 'GET https://$LAB_IP_HARBOR_2/api/v2.0/health with --cacert $REPO_ROOT/certs/homelab-root.pve-lab.crt; require status healthy; use no other variables').

caution(harbor, 'the data volume holds images and the database: grow only, never recreate casually').
caution(harbor, 'the version is pinned by the role').
caution(harbor, 'the database password cannot be changed by editing the configuration after the first install').
