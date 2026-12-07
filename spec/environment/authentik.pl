% This lab's values for authentik. Non-secret. address and vmid are proposals: free in the repository, not yet checked live.
:- discontiguous value/3, flow_in/4, flow_status/4, secret_variable/3, forbidden_variable/2, secret_entry/2, store_entry/3.

value(authentik, stack, 'authentik-2-stack').
value(authentik, hostname, 'authentik-2').
value(authentik, playbook, 'deploy-authentik-2').
value(authentik, node, 'pve-lab').
value(authentik, address, '192.168.20.22').
value(authentik, address_variable, 'lab_ip_authentik_2').
value(authentik, vmid, 20022).
value(authentik, conntrack_zone, 18).
value(authentik, gateway_variable, 'lab_gw_mgmt').
value(authentik, template_name, 'debian-13.1-2-docker-template.tar.gz').
value(authentik, operator_username, operator).

flow_in(authentik, workstation, 'authentik-https-standard', 'operator browser and smoke test').
flow_status(authentik, workstation, 'authentik-https-standard', proposed).
flow_in(authentik, 'proxy-2', 'authentik-https-standard', 'the sign-on route').
flow_status(authentik, 'proxy-2', 'authentik-https-standard', proposed).
flow_in(authentik, 'graylog-2', 'authentik-ldaps', 'log server logins').
flow_status(authentik, 'graylog-2', 'authentik-ldaps', proposed).
flow_in(step_ca, 'authentik-2', 'step-ca-acme', 'certificate issue and renewal').
flow_status(step_ca, 'authentik-2', 'step-ca-acme', proposed).

secret_variable(authentik, secret_key, 'AUTHENTIK_2_SECRET_KEY').
secret_variable(authentik, db_password, 'AUTHENTIK_2_POSTGRES_PASSWORD').
secret_variable(authentik, bootstrap_password, 'AUTHENTIK_2_BOOTSTRAP_PASSWORD').
secret_variable(authentik, api_token, 'AUTHENTIK_2_API_TOKEN').
secret_variable(authentik, operator_password, 'AUTHENTIK_2_OPERATOR_PASSWORD').
secret_variable(authentik, ldap_password, 'AUTHENTIK_2_LDAP_PASSWORD').
secret_variable(authentik, ca_provisioner_password, 'STEP_CA_2_PROVISIONER_PASSWORD').
forbidden_variable(authentik, 'AUTHENTIK_SECRET_KEY').
forbidden_variable(authentik, 'AUTHENTIK_POSTGRES_PASSWORD').
forbidden_variable(authentik, 'AUTHENTIK_SUPERUSER_PASSWORD').
forbidden_variable(authentik, 'AUTHENTIK_SUPERUSER_API_TOKEN').
forbidden_variable(authentik, 'STEP_CA_PROVISIONER_PASSWORD').
forbidden_variable(authentik, 'LAB_DOMAIN').
secret_entry(authentik, 'services/authentik-2').
store_entry('services/authentik-2', 'AUTHENTIK_2_SECRET_KEY', generated).
store_entry('services/authentik-2', 'AUTHENTIK_2_POSTGRES_PASSWORD', generated).
store_entry('services/authentik-2', 'AUTHENTIK_2_BOOTSTRAP_PASSWORD', generated).
store_entry('services/authentik-2', 'AUTHENTIK_2_API_TOKEN', generated).
store_entry('services/authentik-2', 'AUTHENTIK_2_OPERATOR_PASSWORD', generated).
store_entry('services/authentik-2', 'AUTHENTIK_2_LDAP_PASSWORD', generated).
