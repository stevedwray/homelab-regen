% This lab's values for ci_runner. Non-secret. address and vmid are proposals: free in the repository, not yet checked live.
:- discontiguous value/3, flow_in/4, flow_status/4, secret_variable/3, forbidden_variable/2, secret_entry/2, store_entry/3.

value(ci_runner, stack, 'ci-runner-2-stack').
value(ci_runner, hostname, 'ci-runner-2').
value(ci_runner, playbook, 'deploy-ci-runner-2').
value(ci_runner, node, 'pve-lab').
value(ci_runner, address, '192.168.10.66').
value(ci_runner, address_variable, 'lab_ip_ci_runner_2').
value(ci_runner, vmid, 10066).
value(ci_runner, conntrack_zone, 20).
value(ci_runner, gateway_variable, 'lab_gw_build').
value(ci_runner, template_name, 'debian-13.1-2-docker-template.tar.gz').
value(ci_runner, public_domain_variable, 'LAB_PUBLIC_DOMAIN_2').

% ssh is not a provided service: the record uses protocol tcp, port 22.
flow_in(ci_runner, workstation, 'ssh', 'operator smoke test').
flow_status(ci_runner, workstation, 'ssh', proposed).
flow_in(proxy, 'ci-runner-2', 'proxy-https', 'pull by the registry name').
flow_status(proxy, 'ci-runner-2', 'proxy-https', proposed).
flow_in(harbor, 'ci-runner-2', 'registry-https', 'create the push account and retention').
flow_status(harbor, 'ci-runner-2', 'registry-https', proposed).

secret_variable(ci_runner, registry_password, 'HARBOR_2_ADMIN_PASSWORD').
forbidden_variable(ci_runner, 'HARBOR_ADMIN_PASSWORD').
forbidden_variable(ci_runner, 'LAB_IP_HARBOR').
forbidden_variable(ci_runner, 'LAB_DOMAIN').
forbidden_variable(ci_runner, 'LAB_FQDN_HARBOR').
