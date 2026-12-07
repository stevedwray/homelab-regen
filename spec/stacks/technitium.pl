% The DNS server: what it IS and what it must DO. This file is the authority for technitium.
% A STANDALONE, near-empty Technitium DNS server in a container. It serves its own zones only: no recursion and no outbound DNS (operator 2026-12-08).

runs_as(technitium, docker_compose).
size(technitium, cores, 1).
size(technitium, memory, 2048).
size(technitium, swap, 1024).
size(technitium, rootfs_size, 12).
property(technitium, storage_profile, 'platform-default').
property(technitium, deployment_tier, platform).
property(technitium, portainer_agent, false).
zone(technitium, mgmt_seg).
depends_on(technitium, apt_cacher).
depends_on(technitium, step_ca).
provides(technitium, 'dns-authority', 53, tcp).
provides(technitium, 'dns-authority-udp', 53, udp).
provides(technitium, 'technitium-https', 53443, tcp).
tag(technitium, dns).
tag(technitium, infrastructure).
tag(technitium, docker).

% docker_volume(Service, Size, BackupPolicy): the volume holding images and container data.
docker_volume(technitium, '6G', include).

% image(Service, Reference): pulled straight from the public source. This is bootstrap exception e2; a later pass moves it to a registry.
image(technitium, 'docker.io/technitium/dns-server:15.2.0').

requires_secret(technitium, admin_password, 'the DNS server\'s admin password').
requires_secret(technitium, ca_provisioner_password, 'passphrase of the NEW certificate authority\'s provisioner, to issue the certificate').

step(technitium, 1, 'wait for the guest to accept a connection, then gather facts (the certificate role needs them); fail first, before any role, if certs/homelab-root.pve-lab.crt (value(step_ca, root_cert_output, P)) is missing from the repository: the base role would otherwise install another lab\'s root').
step(technitium, 2, 'assert both secrets are non-empty before anything is written').
step(technitium, 3, 'apply the base role, then the Docker base role with the settings in setting/3; write no daemon.json of your own; set the outbound proxy of the container runtime (proxy_use/3, container_runtime)').
step(technitium, 4, 'retire the container-management agent with its role').
step(technitium, 5, 'copy the new CA\'s root certificate from the repository (value(step_ca, root_cert_output, P)) to value(technitium, ca_root_on_guest, G), mode 0644, and run update-ca-certificates; fail if the repository file is missing').
step(technitium, 6, 'apply the certificate role against the NEW CA with every role input in setting/3 and role_input/4 set explicitly, including a PKCS#12 bundle at /etc/lxc-tls/tls.pfx and extra names: the server\'s name in its zone, 127.0.0.1, localhost; downloads go through the outbound proxy (proxy_use/3, downloads)').
step(technitium, 7, 'create /opt/technitium-stack (0750) and write its .env (0600, no_log) holding DNS_SERVER_ADMIN_PASSWORD').
step(technitium, 8, 'write docker-compose.yml: one service using image/2, restart unless-stopped, bridge networking (not host), publishing publish/4; DNS_SERVER_DOMAIN = the server\'s name in its zone, DNS_SERVER_ADMIN_USERNAME admin, DNS_SERVER_PREFER_IPV6 "false"; a named volume at /etc/dns; /etc/lxc-tls mounted read-only at /certs').
step(technitium, 9, 'validate the compose file, start it, recreate it when the compose file changed').
step(technitium, 10, 'wait for the API: GET http://127.0.0.1:5380/api/user/session/get until it answers 200, 400 or 401; then log in by POST form (user, pass) and keep the token; all API calls run on the guest against that address, no_log where the token or password appears').
step(technitium, 11, 'turn on HTTPS by POST /settings/set (Authorization: Bearer token, form body): webServiceEnableTls true, webServiceUseSelfSignedTlsCertificate false, webServiceTlsCertificatePath /certs/tls.pfx, webServiceTlsCertificatePassword empty, webServiceHttpToTlsRedirect false; and in the same call recursion Deny').
step(technitium, 12, 'create the zone value(technitium, zone_name, Z) with the technitium_zone role, then publish record/3 with the technitium_dns_record role, ptr false').
step(technitium, 13, 'verify from the guest: the new zone answers for the server\'s own name, and a public name is NOT resolved').
step(technitium, 14, 'last: apply the unattended_upgrades role, after every package task').

% publish(Service, HostBinding, ContainerPort, Protocol). 5380 is plain HTTP for the playbook only: loopback.
publish(technitium, '53', 53, tcp).
publish(technitium, '53', 53, udp).
publish(technitium, '53443', 53443, tcp).
publish(technitium, '127.0.0.1:5380', 5380, tcp).

% record(Service, Label, Of): an A record in the new zone pointing at the address of Of. Label is relative to the zone, never a full name.
record(technitium, 'technitium-2', technitium).
record(technitium, 'step-ca-2', step_ca).

uses_role(technitium, lxc_base).
uses_role(technitium, docker_base).
uses_role(technitium, portainer_agent_retire).
uses_role(technitium, lxc_tls).
uses_role(technitium, technitium_zone).
uses_role(technitium, technitium_dns_record).
uses_role(technitium, unattended_upgrades).
% template_provides(Service, What): already in the guest template; do not install it.
template_provides(technitium, 'the container runtime with its compose plugin').
template_provides(technitium, 'dig (package dnsutils)').

setting(technitium, monitoring_enabled, false).
setting(technitium, docker_base_manage_daemon_json, true).
% The role's default sends container logs to a local forwarder that does not exist with monitoring off: containers would fail to start.
setting(technitium, docker_base_log_driver, local).
setting(technitium, lxc_tls_step_ca_ip, 'the address of the new CA, from value(step_ca, address_variable, V)').
setting(technitium, lxc_tls_step_ca_provisioner, 'homelab-admin').
setting(technitium, lxc_tls_step_ca_provisioner_password, 'from this service\'s secret_variable for ca_provisioner_password').
setting(technitium, lxc_tls_root_cert, 'value(technitium, ca_root_on_guest, G)').

excludes(technitium, 'joining or forming a DNS cluster').
excludes(technitium, 'serving or copying any existing zone').
excludes(technitium, 'DHCP').
excludes(technitium, 'acting as a resolver for any existing client').
excludes(technitium, 'single sign-on').
excludes(technitium, 'enrolment in vulnerability scanning').
excludes(technitium, 'enrolment as a security agent').
excludes(technitium, 'enrolment in monitoring services').

smoke_test(technitium, 'against $LAB_IP_TECHNITIUM_2: dig the server\'s own name in the new zone and require the right address; dig a public name and require that no address comes back; GET https://$LAB_IP_TECHNITIUM_2:53443/ with --cacert $REPO_ROOT/certs/homelab-root.pve-lab.crt and require success; use no other variables').

caution(technitium, 'DNS_SERVER_* variables apply only on the first start; later changes go through the API').
caution(technitium, 'the new certificate authority must already be deployed: its root file and its provisioner are used').
