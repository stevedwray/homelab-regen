% The package cache: what it IS and what it must DO. This file is the authority for apt_cacher.
% apt-cacher-ng, caching Debian packages for the other guests. A native service, not a container workload.

runs_as(apt_cacher, systemd).
size(apt_cacher, cores, 1).
size(apt_cacher, memory, 1024).
size(apt_cacher, swap, 512).
size(apt_cacher, rootfs_size, 8).
property(apt_cacher, storage_profile, 'platform-default').
property(apt_cacher, deployment_tier, platform).
property(apt_cacher, portainer_agent, false).
property(apt_cacher, docker_enabled, false).
property(apt_cacher, apt_cacher_host, '').   % it is the cache: it never proxies through one
zone(apt_cacher, infra_seg).
provides(apt_cacher, 'apt-proxy', 3142, tcp).
tag(apt_cacher, 'apt-cache').
tag(apt_cacher, infrastructure).
tag(apt_cacher, build).

% data_volume(Service, LogicalName, Path, Size, BackupPolicy): its own volume, separate from the root disk (operator 2026-12-07).
% Not backed up: everything in it can be downloaded again.
data_volume(apt_cacher, 'apt-cache', '/var/cache/apt-cacher-ng', '20G', exclude).

requires_secret(apt_cacher, admin_password, 'login for the cache\'s report and maintenance page').

step(apt_cacher, 1, 'wait for the guest to accept a connection, then gather facts; fail first, before any role, if certs/homelab-root.pve-new.crt (value(step_ca, root_cert_output, P)) is missing from the repository: the base role would otherwise install another lab\'s root').
step(apt_cacher, 2, 'apply the base role; retire the container-management agent with its role (a platform guest has none)').
step(apt_cacher, 3, 'assert the admin password is non-empty before anything is written').
step(apt_cacher, 4, 'refresh the package lists and install the apt-cacher-ng package (the base role does not refresh them)').
step(apt_cacher, 5, 'make the data volume\'s directory owned by the apt-cacher-ng user and group: the mounted volume starts out owned by root').
step(apt_cacher, 6, 'in /etc/apt-cacher-ng/acng.conf set PassThroughPattern to allow HTTPS pass-through to passthrough_host/2 on port 443 and to nothing else').
step(apt_cacher, 7, 'in /etc/apt-cacher-ng/security.conf set `AdminAuth: admin:<password>` (owner root, group apt-cacher-ng, mode 0640, no_log)').
step(apt_cacher, 8, 'enable and start apt-cacher-ng; restart it when either file or the directory ownership changed').
step(apt_cacher, 9, 'wait until port 3142 answers').
step(apt_cacher, 10, 'last: apply the unattended_upgrades role, after every package task').

passthrough_host(apt_cacher, 'packages.wazuh.com').
passthrough_host(apt_cacher, 'apt.grafana.com').
passthrough_host(apt_cacher, 'download.docker.com').
passthrough_host(apt_cacher, 'esm.ubuntu.com').

uses_role(apt_cacher, lxc_base).
uses_role(apt_cacher, portainer_agent_retire).
uses_role(apt_cacher, unattended_upgrades).
setting(apt_cacher, monitoring_enabled, false).

excludes(apt_cacher, 'enrolment in vulnerability scanning').
excludes(apt_cacher, 'enrolment as a security agent').
excludes(apt_cacher, 'enrolment in monitoring services').

smoke_test(apt_cacher, 'GET http://$LAB_IP_APT_CACHER_2:3142/acng-report.html and require success; use no other variables').

caution(apt_cacher, 'port 3142 is written into every consumer\'s apt configuration; do not change it casually').
