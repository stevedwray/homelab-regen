% This lab's values for openbao (task 5). Non-secret. address and vmid are proposals: free in the repository, not yet checked live.
% node 'pve-new' is provisional: the new server has no name yet (open/1 in bootstrap.pl).
:- discontiguous value/3, flow_in/4, flow_status/4, secret_variable/3, forbidden_variable/2, secret_entry/2.

value(openbao, stack, 'openbao-2-stack').
value(openbao, hostname, 'openbao-2').
value(openbao, playbook, 'deploy-openbao-2').
value(openbao, node, 'pve-new').
value(openbao, address, '192.168.20.21').
value(openbao, address_variable, 'lab_ip_openbao_2').
value(openbao, vmid, 20021).
value(openbao, conntrack_zone, 15).
value(openbao, gateway_variable, 'lab_gw_mgmt').
value(openbao, template_name, 'debian-13.1-2-docker-template.tar.gz').

flow_in(openbao, workstation, 'openbao-api', 'deploys read secrets; the operator writes them').
flow_status(openbao, workstation, 'openbao-api', proposed).

secret_variable(openbao, ca_provisioner_password, 'STEP_CA_2_PROVISIONER_PASSWORD').
forbidden_variable(openbao, 'STEP_CA_PASSWORD').
forbidden_variable(openbao, 'STEP_CA_PROVISIONER_PASSWORD').
