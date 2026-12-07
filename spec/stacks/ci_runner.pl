% The scheduled-jobs guest. Operator 2026-12-08: the registry re-pull timer only. This file is the authority for ci_runner.

runs_as(ci_runner, systemd).
size(ci_runner, cores, 2).
size(ci_runner, memory, 2048).
size(ci_runner, swap, 1024).
size(ci_runner, rootfs_size, 12).
property(ci_runner, storage_profile, 'platform-default').
property(ci_runner, deployment_tier, platform).
property(ci_runner, portainer_agent, false).
zone(ci_runner, build_seg).
depends_on(ci_runner, harbor).
depends_on(ci_runner, proxy).        % images are pulled by the registry's public name
depends_on(ci_runner, apt_cacher).
tag(ci_runner, ci).
tag(ci_runner, infrastructure).
docker_volume(ci_runner, '10G', include).

requires_secret(ci_runner, registry_password, 'the registry administrator, used once to create the timer\'s own push account').

step(ci_runner, 1, 'wait for the guest to accept a connection, then gather facts; fail first, before any role, if certs/homelab-root.pve-lab.crt is missing from the repository').
step(ci_runner, 2, 'assert the password and the public domain are non-empty before anything is written').
step(ci_runner, 3, 'apply the base role, then the Docker base role with setting/3; retire the container-management agent with its role').
step(ci_runner, 4, 'apply harbor_repull with every input in role_input/4 set explicitly. The image list is every image/2 of pve-lab\'s guests, written as the registry\'s proxy-cache path (docker.io -> dockerhub/, ghcr.io -> ghcr/); official images keep library/').
step(ci_runner, 5, 'last: apply the unattended_upgrades role').

uses_role(ci_runner, lxc_base).
uses_role(ci_runner, docker_base).
uses_role(ci_runner, portainer_agent_retire).
uses_role(ci_runner, harbor_repull).
uses_role(ci_runner, unattended_upgrades).
template_provides(ci_runner, 'the container runtime with its compose plugin').
setting(ci_runner, monitoring_enabled, false).
setting(ci_runner, docker_base_manage_daemon_json, true).
setting(ci_runner, docker_base_log_driver, local).
setting(ci_runner, harbor_repull_enabled, true).
setting(ci_runner, harbor_repull_registry_host, 'registry.<public domain>').
setting(ci_runner, harbor_repull_admin_host, 'the new registry\'s address').
setting(ci_runner, harbor_repull_admin_port, 443).
setting(ci_runner, harbor_repull_admin_ca_path, 'certs/homelab-root.pve-lab.crt in the repository').
setting(ci_runner, harbor_repull_admin_password, 'from this service\'s secret_variable').

excludes(ci_runner, 'a GitHub Actions runner or any GitHub credential').
excludes(ci_runner, 'container usage reporting').
excludes(ci_runner, 'enrolment in vulnerability scanning').
excludes(ci_runner, 'enrolment as a security agent').
excludes(ci_runner, 'enrolment in monitoring services').

smoke_test(ci_runner, 'over SSH to $LAB_IP_CI_RUNNER_2: harbor-repull.timer is active and enabled; use no other variables').

caution(ci_runner, 'the timer cannot work until the registry\'s public name resolves and has a certificate the guest trusts').
