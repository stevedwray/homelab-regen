:- discontiguous role_input/4, role_does/2, includes/3, role_default_reads/3, role_reads/3, role_output/3.
% Shared roles that exist in the target repository. Reference them by name; do not rewrite them. These facts say what they do on your behalf.
% Read from the role code on 2026-12-07.

role(lxc_base, 'first step on every guest').
role(node_exporter, 'OS metrics, served with TLS and basic auth; included by lxc_base').
role(rsyslog_forward, 'forwards system logs to the log service; included by lxc_base').
role_input(rsyslog_forward, rsyslog_forward_target_host, playbook, 'where to send; the default is the existing log server').
role_input(rsyslog_forward, rsyslog_forward_target_port, playbook, 'port').
role_input(rsyslog_forward, rsyslog_inbound_enabled, playbook, 'also receive on 514 TCP and UDP').
role(portainer_agent_retire, 'removes the container-management agent').
role_does(portainer_agent_retire, 'stops, disables and (where possible) masks the agent unit and removes its container; the playbook needs no task of its own for this').
role(unattended_upgrades, 'automatic security updates; applied last, never from lxc_base').

% role_input(Role, Name, SuppliedBy, Use)
role_input(lxc_base, dns_server, inventory, 'written to /etc/resolv.conf; falls back to public DNS if it cannot resolve').
role_input(lxc_base, apt_cacher_host, inventory, 'package cache on port 3142; apt fetches directly when it does not answer').
role_input(lxc_base, 'PVE_ENV', environment, 'chooses which root certificate file to install').

% role_does(Role, What)
role_does(lxc_base, 'sets the resolver').
role_does(lxc_base, 'configures apt through the package cache').
role_does(lxc_base, 'installs a root certificate: certs/homelab-root.<PVE_ENV>.crt if it exists, otherwise the shared certs/homelab-root.crt, always as /usr/local/share/ca-certificates/homelab-root.crt on the guest; skips only if neither exists. lxc_base_shared_root_fallback false (carried_fix/2) stops it using the shared file').
role_does(lxc_base, 'ensures a machine id; removes OpenIPMI and promtail').

role_does(unattended_upgrades, 'installs unattended-upgrades for Debian security updates only, with no automatic reboot').
role_does(unattended_upgrades, 'unmasks and enables the daily apt timers; it must run after the other package tasks or it competes for the package lock').

% includes(Role, Included, Switches): Included runs only while every switch is true. Switches default to true.
includes(lxc_base, node_exporter, [monitoring_enabled, node_exporter_enabled]).
includes(lxc_base, rsyslog_forward, [monitoring_enabled]).
includes(technitium_dns_record, technitium_zone, []).   % only runs for the reverse zones of records with ptr true

% role_contacts(Role, Service, Why)
role_contacts(lxc_base, apt_cacher, 'packages (optional)').
role_contacts(node_exporter, step_ca, 'gets its certificate from the CA at LAB_IP_STEP_CA; skipped if unreachable').
role_contacts(rsyslog_forward, graylog, 'sends logs to LAB_IP_GRAYLOG port 514').

% role_reads(Role, EnvName, secret|setting): environment variables the role needs
role_reads(node_exporter, 'STEP_CA_PROVISIONER_PASSWORD', secret).
role_reads(node_exporter, 'NODE_EXPORTER_SCRAPE_PASSWORD', secret).
role_reads(node_exporter, 'NODE_EXPORTER_SCRAPE_PASSWORD_HASH', secret).
role_reads(node_exporter, 'LAB_IP_STEP_CA', setting).
role_reads(node_exporter, 'STEP_CA_PROVISIONER_NAME', setting).
role_default_reads(rsyslog_forward, 'LAB_IP_GRAYLOG', rsyslog_forward_target_host).

role(docker_base, 'prepares the container runtime already in the guest template; removes old images daily').
role(lxc_tls, 'issues one certificate from a CA for a service that terminates TLS itself, and renews it daily').
role(technitium_zone, 'ensures one DNS zone exists, through the server\'s API').
role(technitium_dns_record, 'publishes A records, through the server\'s API').

role_does(docker_base, 'starts the runtime and installs its Python library; writes daemon.json only when docker_base_manage_daemon_json is true').
role_input(docker_base, docker_base_log_driver, playbook, 'default syslog, to a forwarder installed only with monitoring').
role_input(lxc_tls, lxc_tls_step_ca_ip, playbook, 'the CA to ask; the default is the existing CA').
role_input(lxc_tls, lxc_tls_step_ca_provisioner_password, playbook, 'the default reads the existing CA\'s password').
role_input(lxc_tls, lxc_tls_step_ca_provisioner, playbook, 'the default reads an environment variable').
role_input(lxc_tls, lxc_tls_root_cert, playbook, 'the default is the existing root').
role_input(lxc_tls, lxc_tls_extra_sans, playbook, 'names clients connect to; the guest address is always included').
role_input(lxc_tls, lxc_tls_pkcs12_file, playbook, 'also write a PKCS#12 bundle').
% Read from the role's defaults on 2026-12-16. These are the only names it reads: a different name sets nothing.
role_input(lxc_tls, lxc_tls_key_group, playbook, 'group that owns the key file, a name or a number (default root); a container that runs as another user needs its group here').
role_input(lxc_tls, lxc_tls_key_owner, playbook, 'owner of the key file (default root)').
role_input(lxc_tls, lxc_tls_key_mode, playbook, 'mode of the key file (default 0640)').
role_input(lxc_tls, lxc_tls_dir, playbook, 'the directory it writes into (default /etc/lxc-tls)').
role_input(lxc_tls, lxc_tls_reload_command, playbook, 'a command it runs after a certificate is issued or renewed, also from the daily renewal; empty by default. This is how a renewal restarts a container').
role_output(lxc_tls, '/etc/lxc-tls/tls.crt', 'the certificate, readable by everyone; under lxc_tls_dir').
role_output(lxc_tls, '/etc/lxc-tls/tls.key', 'the private key; owner lxc_tls_key_owner, group lxc_tls_key_group, mode lxc_tls_key_mode; under lxc_tls_dir').
role_output(lxc_tls, lxc_tls_root_cert, 'the CA root certificate, installed on the guest').
role_does(lxc_tls, 'fails if there is no certificate and the CA cannot be reached; renewal later contacts the CA from the guest').
role_input(technitium_zone, technitium_zone_name, playbook, 'the zone').
role_input(technitium_zone, technitium_api_base, playbook, 'API address ending /api; the caller has already logged in').
role_input(technitium_zone, technitium_token, playbook, 'API token').
role_input(technitium_dns_record, technitium_dns_record_records, playbook, 'list of {name, zone, ip, ptr}, where name is the label only (the role appends .zone); also needs technitium_api_base and technitium_token').

% role_default_reads(Role, EnvName, Variable): read only when the playbook does not set Variable.
role_default_reads(lxc_tls, 'LAB_IP_STEP_CA', lxc_tls_step_ca_ip).
role_default_reads(lxc_tls, 'STEP_CA_PROVISIONER_PASSWORD', lxc_tls_step_ca_provisioner_password).
role_default_reads(lxc_tls, 'STEP_CA_PROVISIONER_NAME', lxc_tls_step_ca_provisioner).
role_does(lxc_tls, 'downloads the step CLI from GitHub when the guest does not have it').

% Registry roles, read from the role code on 2026-12-08.
role(harbor_installer, 'downloads, configures and starts the registry from its upstream installer, with HTTPS from a certificate already on the guest').
role(harbor_postconfigure, 'configures a running registry through its API: breakglass user, proxy-cache projects, mirror project, robot account, scan schedule, optional single sign-on').
role(harbor_repull, 'a daily timer that pulls a list of images through the registry and pushes them into the mirror project').

role_does(harbor_installer, 'installs version harbor_installer_version (2.15.2) with data on /var/lib/harbor and a systemd unit').
role_input(harbor_installer, harbor_installer_hostname, playbook, 'the name clients use; no default').
role_input(harbor_installer, harbor_installer_external_url, playbook, 'the public https URL').
role_input(harbor_installer, harbor_installer_tls_enabled, playbook, 'serve HTTPS from /etc/lxc-tls').
role_input(harbor_installer, harbor_installer_admin_password, playbook, 'the default reads the existing variable').
role_input(harbor_installer, harbor_installer_db_password, playbook, 'the default reads the existing variable').
role_default_reads(harbor_installer, 'HARBOR_ADMIN_PASSWORD', harbor_installer_admin_password).
role_default_reads(harbor_installer, 'HARBOR_DB_PASSWORD', harbor_installer_db_password).

role_does(harbor_postconfigure, 'prints a new robot account\'s secret into the play output (carried_fix/2)').
role_input(harbor_postconfigure, harbor_postconfigure_ca_path, playbook, 'the default is the existing root').
role_input(harbor_postconfigure, harbor_postconfigure_admin_password, playbook, 'the default reads the existing variable').
role_input(harbor_postconfigure, harbor_postconfigure_breakglass_username, playbook, 'a local administrator').
role_input(harbor_postconfigure, harbor_postconfigure_breakglass_password, playbook, 'the default reads a shared existing variable').
role_input(harbor_postconfigure, harbor_postconfigure_oidc_enabled, playbook, 'false until sign-on exists').
role_input(harbor_postconfigure, harbor_postconfigure_cve_allowlists, playbook, 'the default is the existing lab\'s allowed vulnerabilities').
role_input(harbor_postconfigure, harbor_postconfigure_verify_scan_smoke_registry_url, playbook, 'where the scan check pulls from').
role_input(harbor_postconfigure, harbor_postconfigure_steve_username, playbook, 'only used with single sign-on').
role_input(harbor_postconfigure, harbor_postconfigure_steve_email, playbook, 'only used with single sign-on').
role_default_reads(harbor_postconfigure, 'HARBOR_ADMIN_PASSWORD', harbor_postconfigure_admin_password).
role_default_reads(harbor_postconfigure, 'BREAKGLASS_PASSWORD', harbor_postconfigure_breakglass_password).
role_default_reads(harbor_postconfigure, 'HARBOR_BREAKGLASS_USERNAME', harbor_postconfigure_breakglass_username).
role_reads(harbor_postconfigure, 'HARBOR_EXTERNAL_URL', setting).   % only as the default of the scan check\'s pull address; setting that input avoids it
role_default_reads(harbor_postconfigure, 'HARBOR_STEVE_USERNAME', harbor_postconfigure_steve_username).
role_default_reads(harbor_postconfigure, 'HARBOR_STEVE_EMAIL', harbor_postconfigure_steve_email).

role_does(harbor_repull, 'the image list is a file inside the role, naming the existing lab\'s images (carried_fix/2)').
role_input(harbor_repull, harbor_repull_enabled, playbook, 'must be true or the role removes itself').
role_input(harbor_repull, harbor_repull_registry_host, playbook, 'the default is the existing registry name').
role_input(harbor_repull, harbor_repull_admin_host, playbook, 'the default is the existing registry address').
role_input(harbor_repull, harbor_repull_admin_port, playbook, 'HTTPS port').
role_input(harbor_repull, harbor_repull_admin_ca_path, playbook, 'the default is the existing root').
role_input(harbor_repull, harbor_repull_admin_password, playbook, 'the default reads the existing variable').
role_default_reads(harbor_repull, 'LAB_FQDN_HARBOR', harbor_repull_registry_host).
role_default_reads(harbor_repull, 'LAB_DOMAIN', harbor_repull_registry_host).
role_default_reads(harbor_repull, 'LAB_IP_HARBOR', harbor_repull_admin_host).
role_default_reads(harbor_repull, 'HARBOR_HTTPS_PORT', harbor_repull_admin_port).
role_default_reads(harbor_repull, 'HARBOR_ADMIN_PASSWORD', harbor_repull_admin_password).
