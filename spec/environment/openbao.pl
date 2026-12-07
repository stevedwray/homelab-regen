% This lab's values for openbao (task 5). Non-secret. address and vmid are proposals: free in the repository, not yet checked live.
:- discontiguous value/3, secret_variable/3, forbidden_variable/2, secret_entry/2, store_entry/3.

value(openbao, stack, 'openbao-2-stack').
value(openbao, hostname, 'openbao-2').
value(openbao, playbook, 'deploy-openbao-2').
value(openbao, node, 'pve-lab').
value(openbao, address, '192.168.20.21').
value(openbao, address_variable, 'lab_ip_openbao_2').
value(openbao, vmid, 20021).
value(openbao, conntrack_zone, 15).
value(openbao, gateway_variable, 'lab_gw_mgmt').
value(openbao, template_name, 'debian-13.1-2-docker-template.tar.gz').

secret_variable(openbao, ca_provisioner_password, 'STEP_CA_2_PROVISIONER_PASSWORD').
forbidden_variable(openbao, 'STEP_CA_PASSWORD').
forbidden_variable(openbao, 'STEP_CA_PROVISIONER_PASSWORD').
value(openbao, seal_key_id, 'pve-lab-2026-1').
value(openbao, ui_name_variable, 'LAB_FQDN_OPENBAO_2').
value(openbao, ui_name, 'openbao-2.lab2.home.arpa').                 % in technitium's placeholder zone
value(openbao, workstation_network_variable, 'LAB_WORKSTATION_CIDR').  % the operator sets it in the node's env file; not written here
forbidden_variable(openbao, 'LAB_IP_OPENBAO').
forbidden_variable(openbao, 'LAB_FQDN_OPENBAO').

% store_entry(Entry, Field, Source): the new store's manifest entries, and where the seed script gets each value.
% kit: read from the environment (the operator loaded it); generated: made by the script; asked: prompted, not echoed.
store_entry('hosts/pve-lab', 'TF_VAR_pm_api_token_secret', kit).
store_entry('hosts/pve-lab', 'TF_VAR_lxc_password', kit).
store_entry('hosts/pve-lab', 'PROXMOX_READONLY_TOKEN_ID', asked).
store_entry('hosts/pve-lab', 'PROXMOX_READONLY_TOKEN_SECRET', asked).
store_entry('services/step-ca-2', 'STEP_CA_2_PASSWORD', kit).
store_entry('services/step-ca-2', 'STEP_CA_2_PROVISIONER_PASSWORD', kit).
store_entry('services/apt-cacher-2', 'APT_CACHER_2_ADMIN_PASSWORD', generated).
store_entry('services/technitium-2', 'TECHNITIUM_2_ADMIN_PASSWORD', generated).
secret_variable(openbao, oidc_client_secret, 'OPENBAO_2_OIDC_CLIENT_SECRET').
secret_entry(openbao, 'services/openbao-2').
store_entry('services/openbao-2', 'OPENBAO_2_OIDC_CLIENT_SECRET', generated).
