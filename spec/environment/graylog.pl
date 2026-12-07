% This lab's values for graylog. Non-secret. address and vmid are proposals: free in the repository, not yet checked live.
:- discontiguous value/3, flow_in/4, flow_status/4, secret_variable/3, forbidden_variable/2, secret_entry/2, store_entry/3.

value(graylog, stack, 'graylog-2-stack').
value(graylog, hostname, 'graylog-2').
value(graylog, playbook, 'deploy-graylog-2').
value(graylog, node, 'pve-lab').
value(graylog, address, '192.168.20.23').
value(graylog, address_variable, 'lab_ip_graylog_2').
value(graylog, vmid, 20023).
value(graylog, conntrack_zone, 19).
value(graylog, gateway_variable, 'lab_gw_mgmt').
value(graylog, template_name, 'debian-13.1-2-docker-template.tar.gz').
value(graylog, public_domain_variable, 'LAB_PUBLIC_DOMAIN_2').

flow_in(graylog, workstation, 'graylog-http', 'operator smoke test and web interface').
flow_status(graylog, workstation, 'graylog-http', proposed).
flow_in(graylog, 'proxy-2', 'graylog-http', 'the logs route').
flow_status(graylog, 'proxy-2', 'graylog-http', proposed).
flow_in(step_ca, 'graylog-2', 'step-ca-acme', 'certificate issue and renewal').
flow_status(step_ca, 'graylog-2', 'step-ca-acme', proposed).

secret_variable(graylog, password_secret, 'GRAYLOG_2_PASSWORD_SECRET').
secret_variable(graylog, root_password, 'GRAYLOG_2_ROOT_PASSWORD').
secret_variable(graylog, ldap_password, 'AUTHENTIK_2_LDAP_PASSWORD').
secret_variable(graylog, operator_password, 'AUTHENTIK_2_OPERATOR_PASSWORD').
secret_variable(graylog, ca_provisioner_password, 'STEP_CA_2_PROVISIONER_PASSWORD').
forbidden_variable(graylog, 'GRAYLOG_PASSWORD_SECRET').
forbidden_variable(graylog, 'GRAYLOG_ROOT_PASSWORD').
forbidden_variable(graylog, 'GRAYLOG_ROOT_PASSWORD_SHA2').
forbidden_variable(graylog, 'AUTHENTIK_STEVE_PASSWORD').
forbidden_variable(graylog, 'AUTHENTIK_SUPERUSER_PASSWORD').
forbidden_variable(graylog, 'STEP_CA_PROVISIONER_PASSWORD').
forbidden_variable(graylog, 'LAB_DOMAIN').
secret_entry(graylog, 'services/graylog-2').
store_entry('services/graylog-2', 'GRAYLOG_2_PASSWORD_SECRET', generated).
store_entry('services/graylog-2', 'GRAYLOG_2_ROOT_PASSWORD', generated).
