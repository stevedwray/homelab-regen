% This lab's values for technitium (task 3). Non-secret. address and vmid are proposals, checked against the live lab by the reviewer.
% What each predicate means: load.pl.
:- discontiguous value/3, flow_in/4, flow_status/4, secret_variable/3, forbidden_variable/2, secret_entry/2.

% The second DNS server (task 3). It builds on step-ca-2 from task 1.
value(technitium, stack, 'technitium-2-stack').
value(technitium, hostname, 'technitium-2').
value(technitium, playbook, 'deploy-technitium-2').
value(technitium, node, 'pve-tiny').
value(technitium, address, '192.168.20.19').
value(technitium, address_variable, 'lab_ip_technitium_2').
value(technitium, vmid, 20019).
value(technitium, conntrack_zone, 14).
value(technitium, template_name, 'debian-13.1-2-docker-template.tar.gz').
value(technitium, gateway_variable, 'lab_gw_mgmt').
value(technitium, package_cache_variable, 'lab_ip_apt_cacher').
value(technitium, zone_name, 'lab2.home.arpa').          % a placeholder in a reserved domain, not a real one
value(technitium, ca_root_on_guest, '/usr/local/share/ca-certificates/homelab-root.step-ca-2.crt').
flow_in(technitium, workstation, 'dns-authority', 'operator smoke test').
flow_in(technitium, workstation, 'dns-authority-udp', 'operator smoke test').
flow_in(technitium, workstation, 'technitium-https', 'operator smoke test and admin page').
flow_status(technitium, workstation, 'dns-authority', proposed).
flow_status(technitium, workstation, 'dns-authority-udp', proposed).
flow_status(technitium, workstation, 'technitium-https', proposed).
% A flow into ANOTHER guest that this one needs: add it to that guest's flow records.
flow_in(step_ca, 'technitium-2', 'step-ca-acme', 'technitium-2 certificate issue and renewal').
flow_status(step_ca, 'technitium-2', 'step-ca-acme', proposed).
secret_variable(technitium, admin_password, 'TECHNITIUM_2_ADMIN_PASSWORD').
secret_variable(technitium, ca_provisioner_password, 'STEP_CA_2_PROVISIONER_PASSWORD').
forbidden_variable(technitium, 'TECHNITIUM_ADMIN_PASSWORD').
forbidden_variable(technitium, 'STEP_CA_PASSWORD').
forbidden_variable(technitium, 'STEP_CA_PROVISIONER_PASSWORD').
forbidden_variable(technitium, 'LAB_DOMAIN').
secret_entry(technitium, 'services/technitium-2').
