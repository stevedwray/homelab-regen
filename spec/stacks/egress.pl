% The outbound filtering proxy (operator 2026-12-08). All web traffic to the internet goes through it, and it allows each
% guest only its own listed host names. Built first, before the certificate authority. This file is the authority for egress.

runs_as(egress, systemd).     % Squid from Debian
size(egress, cores, 1).
size(egress, memory, 1024).
size(egress, swap, 512).
size(egress, rootfs_size, 8).
property(egress, storage_profile, 'platform-default').
property(egress, deployment_tier, platform).
property(egress, portainer_agent, false).
property(egress, apt_cacher_host, '').
zone(egress, edge_seg).
provides(egress, 'egress-proxy', 3128, tcp).
tag(egress, egress).
tag(egress, proxy).
tag(egress, infrastructure).

step(egress, 1, 'wait for the guest to accept a connection, then gather facts').
step(egress, 2, 'apply the base role; retire the container-management agent with its role; no root certificate is installed until the root file of the new authority exists (setting/3); run this deploy again after that').
step(egress, 3, 'refresh the package lists and install squid').
step(egress, 4, 'write the configuration from proxy_allow/3: one source address list per guest with that guest\'s allowed host names; allow plain HTTP on port 80 and CONNECT on port 443 only; deny everything else, and deny requests for addresses inside the lab or the LAN; no caching, no TLS interception').
step(egress, 5, 'log every request with the source, host name and decision; rotate the log; on the second pass also send it to syslog (log_source/3)').
step(egress, 6, 'check the configuration (squid -k parse), enable and start').
step(egress, 7, 'last: apply the unattended_upgrades role').

uses_role(egress, lxc_base).
uses_role(egress, portainer_agent_retire).
uses_role(egress, unattended_upgrades).
setting(egress, monitoring_enabled, false).
setting(egress, lxc_base_shared_root_fallback, false).   % no root certificate from the existing lab (operator 2026-12-08)

excludes(egress, 'inbound reverse proxying (that is the proxy service)').
excludes(egress, 'enrolment in vulnerability scanning').
excludes(egress, 'enrolment as a security agent').
excludes(egress, 'enrolment in monitoring services').

smoke_test(egress, 'from the workstation: through $LAB_IP_EGRESS_2:3128 a request for a host that is not listed must be refused (403) and squid must be active; use no other variables').

caution(egress, 'while it is down nothing can be built or updated from the internet, and certificate renewal at Let\'s Encrypt waits').
caution(egress, 'a refused request in its log is how a missing outbound entry is found: add it to network.pl, never to the configuration').
