% The secrets store: what it IS and what it must DO. A native service (upstream .deb and systemd), no container runtime.

runs_as(openbao, systemd).
size(openbao, cores, 1).
size(openbao, memory, 1024).
size(openbao, swap, 512).
size(openbao, rootfs_size, 8).
property(openbao, storage_profile, 'platform-default').
property(openbao, deployment_tier, platform).
property(openbao, portainer_agent, false).
property(openbao, apt_cacher_host, '').   % built before the package cache exists
zone(openbao, mgmt_seg).
depends_on(openbao, step_ca).          % not the package cache: that is built after this
provides(openbao, 'openbao-api', 8200, tcp).
tag(openbao, openbao).
tag(openbao, secrets).
tag(openbao, infrastructure).
generates(openbao, recovery_key).

release(openbao, openbao, 'https://github.com/openbao/openbao/releases/download/v2.7.0/openbao_2.7.0_linux_amd64.deb').
checksum(openbao, openbao, sha256, '7412233fef6bbe0e5093aa5461f493dd3a0f6193c8d5a5ba3a7ff475f96f34a2').

requires_secret(openbao, ca_provisioner_password, 'passphrase of the new certificate authority\'s provisioner, to issue the listener certificate').

% host_mount(Service, HostPath, GuestPath, Access): set by the operator as root on the node (the API token cannot).
host_mount(openbao, '/var/lib/openbao-seal', '/srv/openbao-seal', read_only).
host_mount(openbao, 'the node\'s own NAS folder, openbao-snapshots', '/srv/openbao-snapshots', read_write).

step(openbao, 1, 'wait for the guest to accept a connection, then gather facts; fail first, before any role, if certs/homelab-root.pve-lab.crt (value(step_ca, root_cert_output, P)) is missing from the repository: the base role would otherwise install another lab\'s root').
step(openbao, 2, 'apply the base role; retire the container-management agent with its role').
step(openbao, 3, 'refresh the package lists and install ca-certificates, curl, openssl and python3').
step(openbao, 4, 'assert the provisioner password is non-empty before anything is written').
step(openbao, 5, 'download the release (release/3), verify checksum/4, install it keeping our configuration on upgrade').
step(openbao, 6, 'create the data directory (openbao, 0700), TLS directory (openbao, 0750) and log directory (openbao, 0750)').
step(openbao, 7, 'only when the certificate is missing or expires within 15 days: issue it from the new CA with the guest address and the interface name as SANs, for 720h, using a temporary password file (0600, no_log) that is removed even on failure').
step(openbao, 8, 'daily timer: renew the certificate with itself (`step ca renew`, no password stays on the guest), then reload').
step(openbao, 9, 'write the configuration: raft storage, TLS listener on 8200, static seal reading the key file under /srv/openbao-seal, a file audit device declared in the configuration (an API-created one is refused); rotate the audit log').
step(openbao, 10, 'enable the service, but start it ONLY when the seal key file is present; otherwise say which operator action is missing and succeed').
step(openbao, 11, 'when started: read /v1/sys/health with the new root certificate and report initialized and sealed').
step(openbao, 12, 'install the existing snapshot script (see carried_fix/2), a nightly timer and a post-write unit; its credentials are placed by the operator').
step(openbao, 13, 'last: apply the unattended_upgrades role').

uses_role(openbao, lxc_base).
uses_role(openbao, portainer_agent_retire).
uses_role(openbao, unattended_upgrades).
setting(openbao, monitoring_enabled, false).

excludes(openbao, 'enrolment in vulnerability scanning').
excludes(openbao, 'enrolment as a security agent').
excludes(openbao, 'enrolment in monitoring services').
excludes(openbao, 'the dashboard inventory and health exporters').
excludes(openbao, 'any identity or login for GitHub Actions').

smoke_test(openbao, 'GET /v1/sys/health on the guest address with the new root certificate must answer 200 with initialized true and sealed false').

caution(openbao, 'losing the seal key makes the data and every snapshot unreadable').
caution(openbao, 'never initialise a store that already has data').
caution(openbao, 'the key file is on the node\'s own disk (accepted/3): it never goes into the guest\'s disk, a backup of the guest, a snapshot directory or Git').
