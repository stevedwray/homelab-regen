% Shared roles that exist in the target repository. Reference them by name; do not rewrite them. These facts say what they do on your behalf.
% Read from the role code on 2026-12-07.
:- discontiguous role/2, role_does/2.
role(lxc_base, 'first step on every guest').
role(node_exporter, 'OS metrics, served with TLS and basic auth; included by lxc_base').
role(rsyslog_forward, 'forwards system logs to the log service; included by lxc_base').
role(portainer_agent_retire, 'removes the container-management agent').
role_does(portainer_agent_retire, 'stops, disables and (where possible) masks the agent unit and removes its container; the playbook needs no task of its own for this').
role(unattended_upgrades, 'automatic security updates; applied last, never from lxc_base').

% role_input(Role, Name, SuppliedBy, Use)
role_input(lxc_base, dns_server, inventory, 'written to /etc/resolv.conf; falls back to public DNS if it cannot resolve').
role_input(lxc_base, apt_cacher_host, inventory, 'package cache on port 3142; apt fetches directly when it does not answer').
role_input(lxc_base, 'PVE_ENV', environment, 'chooses which root certificate file to install').

% role_does(Role, What)
role_does(lxc_base, 'sets the resolver').
role_does(lxc_base, 'configures apt through the package cache').
role_does(lxc_base, 'installs a root certificate: certs/homelab-root.<PVE_ENV>.crt if it exists, otherwise the shared certs/homelab-root.crt; skips only if neither exists. There is no switch to turn this off').
role_does(lxc_base, 'ensures a machine id; removes OpenIPMI and promtail').

role_does(unattended_upgrades, 'installs unattended-upgrades for Debian security updates only, with no automatic reboot').
role_does(unattended_upgrades, 'unmasks and enables the daily apt timers; it must run after the other package tasks or it competes for the package lock').

% includes(Role, Included, Switches): Included runs only while every switch is true. Switches default to true.
includes(lxc_base, node_exporter, [monitoring_enabled, node_exporter_enabled]).
includes(lxc_base, rsyslog_forward, [monitoring_enabled]).

% role_contacts(Role, Service, Why)
role_contacts(lxc_base, apt_cacher, 'packages (optional)').
role_contacts(node_exporter, step_ca, 'gets its certificate from the CA at LAB_IP_STEP_CA; skipped if unreachable').
role_contacts(rsyslog_forward, graylog, 'sends logs to LAB_IP_GRAYLOG port 514').

% role_reads(Role, EnvName, secret|setting): environment variables the role needs
role_reads(node_exporter, 'STEP_CA_PROVISIONER_PASSWORD', secret).
role_reads(node_exporter, 'NODE_EXPORTER_SCRAPE_PASSWORD', secret).
role_reads(node_exporter, 'NODE_EXPORTER_SCRAPE_PASSWORD_HASH', secret).
role_reads(node_exporter, 'LAB_IP_STEP_CA', setting).
role_reads(rsyslog_forward, 'LAB_IP_GRAYLOG', setting).
