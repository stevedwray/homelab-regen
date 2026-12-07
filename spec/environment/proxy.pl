% This lab's values for proxy. Non-secret. address and vmid are proposals: free in the repository, not yet checked live.
:- discontiguous value/3, flow_in/4, flow_status/4, secret_variable/3, forbidden_variable/2, secret_entry/2, store_entry/3.

value(proxy, stack, 'proxy-2-stack').
value(proxy, hostname, 'proxy-2').
value(proxy, playbook, 'deploy-proxy-2').
value(proxy, node, 'pve-lab').
value(proxy, address, '192.168.30.18').
value(proxy, address_variable, 'lab_ip_proxy_2').
value(proxy, vmid, 30018).
value(proxy, conntrack_zone, 16).
value(proxy, gateway_variable, 'lab_gw_edge').
value(proxy, template_name, 'debian-13.1-2-docker-template.tar.gz').
value(proxy, data_volume_profile, 'durable-default').
value(proxy, public_domain_variable, 'LAB_PUBLIC_DOMAIN_2').
value(proxy, acme_directory_variable, 'LAB_ACME_DIRECTORY_2').
value(proxy, acme_email_variable, 'LAB_ACME_EMAIL_2').

flow_in(proxy, workstation, 'proxy-https', 'the operator\'s browser').
flow_in(proxy, workstation, 'proxy-http', 'redirect to HTTPS').
flow_status(proxy, workstation, 'proxy-https', proposed).
flow_status(proxy, workstation, 'proxy-http', proposed).
% flows into other guests that the proxy needs
flow_in(openbao, 'proxy-2', 'openbao-api', 'web interface route').
flow_status(openbao, 'proxy-2', 'openbao-api', proposed).
flow_in(technitium, 'proxy-2', 'technitium-https', 'publish the public names').
flow_status(technitium, 'proxy-2', 'technitium-https', proposed).

secret_variable(proxy, dns_api_token, 'CF_DNS_API_TOKEN_2').
secret_variable(proxy, dns_server_password, 'TECHNITIUM_2_ADMIN_PASSWORD').
forbidden_variable(proxy, 'CF_DNS_API_TOKEN').
forbidden_variable(proxy, 'TECHNITIUM_ADMIN_PASSWORD').
forbidden_variable(proxy, 'LAB_DOMAIN').
secret_entry(proxy, 'services/proxy-2').
store_entry('services/proxy-2', 'CF_DNS_API_TOKEN_2', asked).
