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

requires_secret(openbao, oidc_client_secret, 'its sign-on application, second pass').

step(openbao, 1, 'wait for the guest to accept a connection, then gather facts; fail first, before any role, if certs/homelab-root.pve-lab.crt (value(step_ca, root_cert_output, P)) is missing from the repository: the base role would otherwise install another lab\'s root').
step(openbao, 2, 'apply the base role; retire the container-management agent with its role').
step(openbao, 3, 'refresh the package lists and install ca-certificates, curl, openssl and python3; write the apt proxy file first (proxy_use/3, apt)').
step(openbao, 4, 'assert the provisioner password is non-empty before anything is written; install the step CLI to /usr/local/bin/step from the same release, checksum and archive member as the certificate authority (release(step_ca, step, U), checksum(step_ca, step, sha256, C), archive_member(step_ca, step, M)), only when missing; downloads go through the outbound proxy (proxy_use/3, downloads)').
step(openbao, 5, 'download the release (release/3), verify checksum/4, install it keeping our configuration on upgrade; downloads go through the outbound proxy (proxy_use/3, downloads)').
step(openbao, 6, 'create /opt/openbao/data (openbao:openbao 0700), /etc/openbao/tls and /var/log/openbao (openbao:openbao 0750), and /etc/openbao-snapshot (root 0700)').
step(openbao, 7, 'only when /etc/openbao/tls/tls.crt or tls.key is missing, or the certificate expires within 15 days: `step ca certificate <name> /etc/openbao/tls/tls.crt /etc/openbao/tls/tls.key --san <name> --san <guest address> --ca-url https://<address of the new CA>:443 --root /usr/local/share/ca-certificates/homelab-root.crt --provisioner homelab-admin --provisioner-password-file <file> --not-after 720h --force`, where <name> is the web interface DNS name (value(openbao, ui_name_variable, V)). The password file is temporary (0600, no_log) and removed even on failure. Afterwards both files belong to openbao: certificate 0644, key 0600').
step(openbao, 8, 'a script and a daily systemd timer (persistent, up to 1h random delay): when the certificate expires within 15 days, `step ca renew --force --ca-url ... --root ... <crt> <key>` (no password stays on the guest), restore owner and modes, `systemctl reload openbao`').
step(openbao, 9, 'write /etc/openbao/openbao.hcl (openbao:openbao 0640) exactly as file_content/3 gives it, and /etc/logrotate.d/openbao; restart on change only when the seal key is present').
step(openbao, 10, 'enable the service, but start it ONLY when the seal key file is present; otherwise say which operator action is missing and succeed').
step(openbao, 11, 'when started: wait up to 60 s for port 8200 to answer, then read /v1/sys/health with the new root certificate (a new store is not initialized yet: that is not a failure) and report initialized and sealed').
step(openbao, 12, 'install the carried {{ playbook_dir }}/../files/openbao/openbao_snapshot.py (see carried_fix/2) to /usr/local/sbin (root 0750); a template unit openbao-snapshot@.service (oneshot, Environment=OPENBAO_ADDR=https://<guest address>:8200, runs it with %i) and openbao-snapshot-nightly.timer (03:30, persistent, starts openbao-snapshot@nightly.service). The after-write snapshot is the same unit with %i = postwrite, started by the carried write tool. The script reads /etc/openbao-snapshot/{role-id,secret-id}, placed by the operator').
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

% file_content(Service, Path, Text). <...> is filled from the values in environment/openbao.pl. Syntax as the existing store runs it on 2.7.0.
file_content(openbao, '/etc/openbao/openbao.hcl', 'ui            = true
cluster_name  = "<node>"
api_addr      = "https://<guest address>:8200"
cluster_addr  = "https://<guest address>:8201"
disable_mlock = true

storage "raft" {
  path    = "/opt/openbao/data"
  node_id = "<hostname>"
}

listener "tcp" {
  address         = "0.0.0.0:8200"
  cluster_address = "0.0.0.0:8201"
  tls_cert_file   = "/etc/openbao/tls/tls.crt"
  tls_key_file    = "/etc/openbao/tls/tls.key"
}

seal "static" {
  current_key_id = "<seal key id>"
  current_key    = "file:///srv/openbao-seal/<seal key id>.key"
}

audit "file" "file" {
  options {
    file_path = "/var/log/openbao/audit.log"
  }
}
').
file_content(openbao, '/etc/logrotate.d/openbao', '/var/log/openbao/audit.log {
  daily
  rotate 30
  compress
  delaycompress
  missingok
  notifempty
  create 0640 openbao openbao
  postrotate
    systemctl reload openbao.service >/dev/null 2>&1 || true
  endscript
}
').

% policy(Service, Name, Text): write exactly these, and no others.
policy(openbao, 'deploy-common', 'path "kv/data/services/*" { capabilities = ["read"] }
path "kv/data/shared/*" { capabilities = ["read"] }').
policy(openbao, 'deploy-host-pve-lab', 'path "kv/data/hosts/pve-lab" { capabilities = ["read"] }').
policy(openbao, snapshot, 'path "sys/storage/raft/snapshot" { capabilities = ["read", "sudo"] }').
policy(openbao, breakglass, 'path "sys/generate-root-token/attempt" { capabilities = ["create", "read", "update", "delete", "sudo"] }
path "sys/generate-root-token/update" { capabilities = ["create", "update", "sudo"] }').
policy(openbao, 'openbao-admin', 'path "*" { capabilities = ["create", "read", "update", "patch", "delete", "list", "sudo"] }').

% Every identity keeps OpenBao's default policy (do not set token_no_default_policy): signing in to the web page needs it.
% auth_role(Service, AuthPath, Name, Settings). <workstation network> and <guest address> come from environment/openbao.pl.
auth_role(openbao, approle, 'deploy-pve-lab', 'token_policies deploy-common, deploy-host-pve-lab; token_ttl 5m; token_max_ttl 15m; secret_id_ttl 0; secret_id and token bound to <workstation network>').
auth_role(openbao, approle, snapshot, 'token_policies snapshot; token_ttl 5m; token_max_ttl 10m; secret_id_ttl 0; secret_id and token bound to <guest address>/32').
auth_role(openbao, approle, breakglass, 'token_policies breakglass; token_ttl and token_max_ttl 15m; secret_id_ttl 0; secret_id and token bound to <workstation network>').
auth_role(openbao, userpass, operator, 'token_policies openbao-admin; token_ttl and token_max_ttl 1h; token bound to <workstation network>; password is the kit\'s local_admin_password').
