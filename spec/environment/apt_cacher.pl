% This lab's values for apt_cacher (task 2). Non-secret. address and vmid are proposals, checked against the live lab by the reviewer.
% What each predicate means: load.pl.
:- discontiguous value/3, flow_in/4, flow_status/4, secret_variable/3, forbidden_variable/2, secret_entry/2.

% The second package cache (task 2).
value(apt_cacher, stack, 'apt-cacher-2-stack').
value(apt_cacher, hostname, 'apt-cacher-2').
value(apt_cacher, playbook, 'deploy-apt-cacher-2').
value(apt_cacher, node, 'pve-tiny').
value(apt_cacher, address, '192.168.40.18').
value(apt_cacher, address_variable, 'lab_ip_apt_cacher_2').
value(apt_cacher, vmid, 40018).
value(apt_cacher, conntrack_zone, 13).
value(apt_cacher, template_name, 'debian-13.1-2-docker-template.tar.gz').
value(apt_cacher, gateway_variable, 'lab_gw_infra').
value(apt_cacher, data_volume_profile, 'durable-default').
flow_in(apt_cacher, workstation, 'apt-proxy', 'operator smoke test').
flow_status(apt_cacher, workstation, 'apt-proxy', proposed).
secret_variable(apt_cacher, admin_password, 'APT_CACHER_2_ADMIN_PASSWORD').
forbidden_variable(apt_cacher, 'APT_CACHER_ADMIN_PASSWORD').
secret_entry(apt_cacher, 'services/apt-cacher-2').
