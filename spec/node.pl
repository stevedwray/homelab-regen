:- discontiguous carried_fix/2.
% Setting up the new server itself, before any guest. Read from the target repository on 2026-12-07.

node('pve-lab').
node_fact(memory, '64 GB').
node_fact(disks, 'one SSD: the installer\'s LVM-thin layout, storage `local` (directory) and `local-lvm` (thin). No ZFS').
node_fact(clustered, 'no: standalone, not joined to any existing node').
node_fact(network, 'one NIC on a router trunk port: LAN untagged, the lab VLANs tagged; the router is the only gateway; the node does no routing or NAT').

% node_zone(Zone, VlanTag): only what the core guests need; add others when something needs them.
node_zone(mgmt_seg, 20).
node_zone(infra_seg, 40).
node_zone(edge_seg, 30).     % the proxy
node_zone(build_seg, 10).    % the scheduled-jobs guest

% node_step(Order, Who, What)
node_step(1,  operator, 'install Proxmox VE 9 with the standard installer, a free static LAN address and the name pve-lab').
node_step(2,  operator, 'give its router port the same VLAN treatment as the existing nodes (a router change: operator approval)').
node_step(3,  script,   'host base configuration with ansible/00-initial-setup/proxmox-initial-setup.yml: no-subscription repositories, upgrade, automation user and API token; no Ceph repository; leave network interfaces as installed').
node_step(4,  operator, 'save the API token, shown once, in the bootstrap note; create the read-only token').
node_step(5,  script,   'network zones with ansible/00-initial-setup/proxmox-sdn-setup.yml from terraform/lxc/network/pve-lab.yaml, with manage_cluster_firewall false: its default writes the cluster firewall off').
node_step(6,  script,   'build the guest template with ansible/00-initial-setup/build-debian-13-template.yml: storage local-lvm, no Portainer agent').
node_step(7,  operator, 'mount an own folder on the NAS for this node: snapshots and guest backups').
node_step(8,  script,   'register the node in the repository (node_file/2, node_edit/2)').
node_step(9,  operator, 'read-only proof: a plan through the new wrapper targets pve-lab and nothing else; the existing nodes are untouched').

% node_file(Path, What): new files
node_file('terraform/lxc/network/pve-lab.yaml', 'node_zone/2 as VLAN zones on vmbr0, shaped like pve-tiny.yaml, with vnet names the network playbook has subnet variables for').
node_file('terraform/lxc/storage/pve-lab.yaml', 'platform-default and durable-default on local-lvm, templates on local').
node_file('.env.pve-lab', 'non-secret values only; see env_rule/1').
node_file('with-secrets-prod-lab', 'a thin wrapper like with-secrets-prod-tiny, naming pve-lab').

% node_edit(Path, What): additive changes to existing files
node_edit('terraform/PRODUCTION_NODES', 'add pve-lab').
node_edit('secrets/manifest.json', 'entry hosts/pve-lab (the API token and read-only token names) and a profile pve-lab with role deploy-pve-lab listing ONLY entries the new store holds').
node_edit('terraform/lxc/flows/nodes.yaml', 'add host-pve-lab with its LAN address').
node_edit('scripts/provision.sh', 'add pve-lab to the accepted environments, the node host name and the firewall step').
node_edit('scripts/firewall_provision.py', 'add pve-lab to FIREWALLED_NODES').

% env_rule(Rule): the wrapper loads the shared .env FIRST, so anything not overridden is the existing lab\'s value.
env_rule('override every LAB_IP_*, TF_VAR_lab_ip_* and LAB_FQDN_* name the shared file sets for a lab service: with the new address, or empty. A check compares the two files and fails on a name left over').
env_rule('set OPENBAO_CACERT to certs/homelab-root.pve-lab.crt and the store address to the new store').
env_rule('set OPENBAO_CRED_DIR to its own directory, so the two stores\' credentials cannot be mixed up').
env_rule('set LAB_DOMAIN explicitly to the new server\'s own zone').
env_rule('set LAB_PUBLIC_DOMAIN_2, LAB_ACME_DIRECTORY_2 and LAB_ACME_EMAIL_2 to the new lab\'s own public name, certificate authority directory and contact: supplied by the operator, never written into this repository').
env_rule('set LAB_WORKSTATION_CIDR to the network the operator\'s workstation is on, and LAB_FQDN_OPENBAO_2 to the store\'s web name').

% carried_fix(Path, Problem): existing code that is tied to the existing lab and must take it as an input before pve-lab uses it.
% The existing nodes' behaviour must not change.
carried_fix('terraform/lxc/ansible/files/openbao/openbao_snapshot.py', 'the existing store\'s address is written into the script').
carried_fix('scripts/openbao_write.py', 'the existing root certificate path is fixed').
carried_fix('terraform/lxc/ansible/playbooks/configure-openbao.yml', 'it creates a deploy role for every production node and configures GitHub and single sign-on, which the new store does not have at first').

% node_rule(Rule)
node_rule('log forwarding from the node is a second pass: logging.pl').
node_rule('nothing runs against an existing node').
node_rule('zero trust: guests are created with blocking on, both directions (network.pl)').
node_rule('pve-lab is production-trust: read-only by default, every change approved').

open('whether the template build and host playbooks need values from existing group_vars files: list what they read as gaps').
carried_fix('terraform/lxc/ansible/roles/harbor_postconfigure', 'it prints a new robot secret into the play output: it must not (the new registry has no use for that robot yet)').
carried_fix('terraform/lxc/ansible/roles/harbor_repull', 'the image list is fixed inside the role: it must come from the playbook').
carried_fix('scripts/firewall_sim_rules.py', 'it always writes policy_out ACCEPT: it cannot restrict outbound').
carried_fix('terraform/lxc/flows', 'connection records describe inbound only: outbound rules need a form of their own, and pve-lab guests start blocking').
carried_fix('terraform/lxc/ansible/roles/harbor_installer', 'its configuration template leaves the outbound proxy fields empty: add harbor_installer_http_proxy, harbor_installer_https_proxy and harbor_installer_no_proxy (default empty)').
carried_fix('terraform/lxc/ansible/roles/lxc_base', 'add lxc_base_shared_root_fallback (default true): false installs only certs/homelab-root.<PVE_ENV>.crt, never the shared file').
