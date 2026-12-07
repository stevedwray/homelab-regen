% This lab's values for egress. Non-secret. address and vmid are proposals: free in the repository, not yet checked live.
value(egress, stack, 'egress-2-stack').
value(egress, hostname, 'egress-2').
value(egress, playbook, 'deploy-egress-2').
value(egress, node, 'pve-lab').
value(egress, address, '192.168.30.19').
value(egress, address_variable, 'lab_ip_egress_2').
value(egress, vmid, 30019).
value(egress, conntrack_zone, 21).
value(egress, gateway_variable, 'lab_gw_edge').
value(egress, template_name, 'debian-13.1-2-docker-template.tar.gz').
