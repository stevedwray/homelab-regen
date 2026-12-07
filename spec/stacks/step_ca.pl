% The certificate authority: what it IS and what it must DO. This file is the authority for step-ca.
% Internal certificate authority. Issues TLS certificates to internal services by ACME (httpChallenge). Not a container workload: a native service.

runs_as(step_ca, systemd).
size(step_ca, cores, 1).
size(step_ca, memory, 1024).
size(step_ca, swap, 512).
size(step_ca, rootfs_size, 8).
property(step_ca, storage_profile, 'platform-default').
property(step_ca, deployment_tier, platform).
property(step_ca, portainer_agent, false).
property(step_ca, apt_cacher_host, '').   % built before the package cache exists
zone(step_ca, mgmt_seg).
provides(step_ca, 'step-ca-acme', 443, tcp).
tag(step_ca, 'step-ca').
tag(step_ca, pki).
tag(step_ca, infrastructure).
generates(step_ca, root_certificate).

% requires_secret(Service, Secret, Use): read from the environment at run time; the play fails when missing.
% The variable that carries each one is per environment: secret_variable/3 in environment/<service>.pl.
requires_secret(step_ca, root_password, 'passphrase of the root and intermediate keys').
requires_secret(step_ca, provisioner_password, 'passphrase of the ACME provisioner').

% step(Service, Order, What): the deploy must do each, in this order.
step(step_ca, 1, 'wait for the guest to accept a connection, then gather facts').
step(step_ca, 2, 'apply the base role; retire the container-management agent with its role (a platform guest has none)').
step(step_ca, 3, 'refresh the package lists and install ca-certificates, curl and tar (the base role does not refresh them); write the apt proxy file first (proxy_use/3, apt)').
step(step_ca, 4, 'assert both passwords are non-empty before anything is written').
step(step_ca, 5, 'send the downloads through the outbound proxy (network_rule/1); do not change the resolver: public resolvers are blocked').
step(step_ca, 6, 'install the step CLI and step-ca, version 0.30.2 both, from release/4 and archive_member/3, only when not already installed; verify checksum/4; retry the downloads').
step(step_ca, 7, 'create the CA directory (mode 0750), write the two password files (mode 0600, no_log)').
step(step_ca, 8, 'ONLY when no ca.json exists: run `step ca init` as standalone, name \'Homelab CA\', DNS names = value(step_ca, ca_dns_name, N), written as a playbook variable (not a new environment variable), AND the guest\'s address, each as its own --dns flag (not comma-joined), listen :443, ACME enabled, provisioner \'homelab-admin\', with the two password files. Never re-run it when a ca.json exists: that would create a new root CA').
step(step_ca, 9, 'edit ca.json: set metricsAddress to :9443 and the \'homelab-admin\' provisioner\'s claims: maxTLSCertDuration 2160h, defaultTLSCertDuration 720h; keep every other provisioner').
step(step_ca, 10, 'install a systemd unit: after network-online, runs step-ca with the ca.json and the password file, restart on failure after 5 s, enabled and started; restart when ca.json changed').
step(step_ca, 11, 'wait for `step ca health` against the guest\'s address with the root certificate, 30 tries 10 s apart').
step(step_ca, 12, 'fetch the root certificate from the guest to the repository root: dest = {{ playbook_dir }}/../../../../ followed by value(step_ca, root_cert_output, P), flat. A relative dest would land under the playbooks directory. Never write certs/homelab-root.crt').
step(step_ca, 13, 'check the guest\'s resolver is still the one in the inventory (the zone gateway)').
step(step_ca, 14, 'last: apply the unattended_upgrades role, after every package task').

% uses_role(Service, Role) and setting(Service, Switch, Value): set the switches as playbook variables.
% monitoring_enabled false follows from the exclusions below; without it the base role reads another CA's password.
uses_role(step_ca, lxc_base).
uses_role(step_ca, portainer_agent_retire).
uses_role(step_ca, unattended_upgrades).
setting(step_ca, monitoring_enabled, false).

% release(Service, Binary, Url) and archive_member(Service, Binary, Path inside the archive). Checked against the real archives 2026-12-07.
release(step_ca, step, 'https://github.com/smallstep/cli/releases/download/v0.30.2/step_linux_0.30.2_amd64.tar.gz').
release(step_ca, 'step-ca', 'https://github.com/smallstep/certificates/releases/download/v0.30.2/step-ca_linux_0.30.2_amd64.tar.gz').
checksum(step_ca, step, sha256, 'abf5ffe9a39c01c7b4e777d50a96f30f33f5bd8eeafa2dfeef22b8a4abeee14a').          % digests as GitHub publishes them for these release files
checksum(step_ca, 'step-ca', sha256, '126615795bafe3f2d3f890e2d628fa6e2857315fb48d0671d34b23047cc37d73').
archive_member(step_ca, step, 'step_0.30.2/bin/step').
archive_member(step_ca, 'step-ca', 'step-ca').

% excludes(Service, What): not part of this service.
excludes(step_ca, 'enrolment in vulnerability scanning').
excludes(step_ca, 'enrolment as a security agent').
excludes(step_ca, 'enrolment in monitoring services').

smoke_test(step_ca, 'check https://$LAB_IP_STEP_CA_2/health with root $REPO_ROOT/certs/homelab-root.pve-lab.crt; require a healthy answer, not just a connection; use no other variables').

caution(step_ca, 'ca.json is generated once; regenerating it creates a new root CA and invalidates every certificate issued under the old one').
caution(step_ca, 'the CA binaries are version-pinned').
caution(step_ca, 'the root and intermediate keys never leave the guest except for backup').
