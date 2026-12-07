% This lab's values for harbor. Non-secret. address and vmid are proposals: free in the repository, not yet checked live.
:- discontiguous value/3, flow_in/4, flow_status/4, secret_variable/3, forbidden_variable/2, secret_entry/2, store_entry/3.

value(harbor, stack, 'harbor-2-stack').
value(harbor, hostname, 'harbor-2').
value(harbor, playbook, 'deploy-harbor-2').
value(harbor, node, 'pve-lab').
value(harbor, address, '192.168.40.19').
value(harbor, address_variable, 'lab_ip_harbor_2').
value(harbor, vmid, 40019).
value(harbor, conntrack_zone, 17).
value(harbor, gateway_variable, 'lab_gw_infra').
value(harbor, template_name, 'debian-13.1-2-docker-template.tar.gz').
value(harbor, data_volume_profile, 'durable-default').
value(harbor, public_domain_variable, 'LAB_PUBLIC_DOMAIN_2').

flow_in(harbor, workstation, 'registry-https', 'operator smoke test and configuration calls').
flow_in(harbor, 'proxy-2', 'registry-https', 'the registry route').
flow_status(harbor, workstation, 'registry-https', proposed).
flow_status(harbor, 'proxy-2', 'registry-https', proposed).
flow_in(step_ca, 'harbor-2', 'step-ca-acme', 'certificate issue and renewal').
flow_status(step_ca, 'harbor-2', 'step-ca-acme', proposed).

secret_variable(harbor, admin_password, 'HARBOR_2_ADMIN_PASSWORD').
secret_variable(harbor, db_password, 'HARBOR_2_DB_PASSWORD').
secret_variable(harbor, breakglass_password, 'HARBOR_2_BREAKGLASS_PASSWORD').
secret_variable(harbor, ca_provisioner_password, 'STEP_CA_2_PROVISIONER_PASSWORD').
forbidden_variable(harbor, 'HARBOR_ADMIN_PASSWORD').
forbidden_variable(harbor, 'HARBOR_DB_PASSWORD').
forbidden_variable(harbor, 'BREAKGLASS_PASSWORD').
forbidden_variable(harbor, 'STEP_CA_PROVISIONER_PASSWORD').
forbidden_variable(harbor, 'LAB_DOMAIN').
secret_entry(harbor, 'services/harbor-2').
store_entry('services/harbor-2', 'HARBOR_2_ADMIN_PASSWORD', generated).
store_entry('services/harbor-2', 'HARBOR_2_DB_PASSWORD', generated).
store_entry('services/harbor-2', 'HARBOR_2_BREAKGLASS_PASSWORD', generated).
