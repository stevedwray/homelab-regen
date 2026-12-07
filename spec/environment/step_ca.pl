% This lab's values for step_ca (task 1). Non-secret. address and vmid are proposals, checked against the live lab by the reviewer.
% What each predicate means: load.pl.
:- discontiguous value/3, flow_in/4, flow_status/4, secret_variable/3, forbidden_variable/2, secret_entry/2.

value(step_ca, stack, 'step-ca-2-stack').
value(step_ca, hostname, 'step-ca-2').
value(step_ca, playbook, 'deploy-step-ca-2').
value(step_ca, node, 'pve-tiny').
value(step_ca, address, '192.168.20.18').
value(step_ca, address_variable, 'lab_ip_step_ca_2').
value(step_ca, vmid, 20018).
value(step_ca, conntrack_zone, 12).
value(step_ca, template_name, 'debian-13.1-2-docker-template.tar.gz').
value(step_ca, dns_address_variable, 'lab_ip_technitium').
value(step_ca, gateway_variable, 'lab_gw_mgmt').
value(step_ca, package_cache_variable, 'lab_ip_apt_cacher').
value(step_ca, ca_dns_name, 'step-ca-2').
value(step_ca, root_cert_output, 'certs/homelab-root.step-ca-2.crt').
% flow_in(Service, From, ProvidedService, Why): the only inbound connections to allow.
flow_in(step_ca, workstation, 'step-ca-acme', 'operator smoke test').
% The operator has NOT approved this flow. flow_status/4 is what the record's status field must say.
% The target repository rejects 'proposed', which is intended while this is a mock-up.
flow_status(step_ca, workstation, 'step-ca-acme', proposed).

% secret_variable(Service, Secret, EnvName): this guest's own variables. forbidden_variable: another CA's; the code must never read them.
secret_variable(step_ca, root_password, 'STEP_CA_2_PASSWORD').
secret_variable(step_ca, provisioner_password, 'STEP_CA_2_PROVISIONER_PASSWORD').
forbidden_variable(step_ca, 'STEP_CA_PASSWORD').
forbidden_variable(step_ca, 'STEP_CA_PROVISIONER_PASSWORD').
secret_entry(step_ca, 'services/step-ca-2').
