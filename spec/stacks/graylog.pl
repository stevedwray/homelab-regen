% Log collection (Graylog). Operator 2026-12-08: basic and smaller. This file is the authority for graylog.

runs_as(graylog, docker_compose).
size(graylog, cores, 2).
size(graylog, memory, 8192).
size(graylog, swap, 0).
size(graylog, rootfs_size, 8).
property(graylog, storage_profile, 'platform-default').
property(graylog, deployment_tier, platform).
property(graylog, portainer_agent, false).
zone(graylog, mgmt_seg).
depends_on(graylog, step_ca).
depends_on(graylog, apt_cacher).
depends_on(graylog, technitium).
depends_on(graylog, authentik).
provides(graylog, 'graylog-http', 9000, tcp).
provides(graylog, 'graylog-syslog-tcp', 514, tcp).
provides(graylog, 'graylog-syslog-udp', 514, udp).
tag(graylog, graylog).
tag(graylog, logging).
tag(graylog, docker).
docker_volume(graylog, '60G', include).

image(graylog, 'docker.io/library/mongo:7.0.45').
image(graylog, 'docker.io/graylog/graylog-datanode:7.2.2').
image(graylog, 'docker.io/graylog/graylog:7.2.2').

requires_secret(graylog, password_secret, 'encrypts stored values and binds the data node; never change it').
requires_secret(graylog, root_password, 'the built-in administrator; its SHA-256 is what the server is given').
requires_secret(graylog, ldap_password, 'the directory search account on the sign-on server').
requires_secret(graylog, operator_password, 'the operator\'s directory account, used once to create their administrator login').
requires_secret(graylog, ca_provisioner_password, 'to issue the certificate from the new CA').

step(graylog, 1, 'wait for the guest to accept a connection, then gather facts; fail first, before any role, if certs/homelab-root.pve-lab.crt is missing from the repository').
step(graylog, 2, 'assert every secret is non-empty before anything is written').
step(graylog, 3, 'apply the base role, then the Docker base role with setting/3; retire the container-management agent with its role; set the outbound proxy of the container runtime (proxy_use/3, container_runtime)').
step(graylog, 4, 'apply rsyslog_forward as a relay with setting/3: receive on 514 TCP and UDP, forward to 127.0.0.1:5140').
step(graylog, 5, 'apply the certificate role: key group 1100, a PKCS#8 copy at /etc/lxc-tls/tls-pkcs8.key, extra names 127.0.0.1 and localhost; renewal restarts the graylog container; downloads go through the outbound proxy (proxy_use/3, downloads)').
step(graylog, 6, 'write graylog.env (0640, no_log): GRAYLOG_PASSWORD_SECRET and GRAYLOG_DATANODE_PASSWORD_SECRET (the same value), GRAYLOG_ROOT_PASSWORD_SHA2 (computed from the password), MONGODB_URI for both (mongodb://mongodb:27017/graylog), GRAYLOG_HTTP_BIND_ADDRESS 0.0.0.0:9000, GRAYLOG_HTTP_EXTERNAL_URI https://logs.<public domain>/, GRAYLOG_HTTP_PUBLISH_URI https://<guest address>:9000/ (without it calls fail certificate checks)').
step(graylog, 7, 'JVM heaps for an 8 GB guest: OpenSearch 3g, data node 1g (fixed values, not computed from total memory, or the two together take all of it)').
step(graylog, 8, 'build a Java truststore from the image\'s default one plus the new root, rebuilt when the root changes').
step(graylog, 9, 'compose: mongodb with a health check, datanode (hostname datanode), graylog with TLS on 9000 from /etc/lxc-tls, the truststore, port 9000 and 127.0.0.1:5140').
step(graylog, 10, 'first start only (health is not ALIVE): read the one-time preflight password from the container log (no_log), then POST api/ca/create, api/renewal_policy (AUTOMATIC, P30D), api/generate, wait for a data node in api/data_nodes, POST api/status/finish-config; wait for api/system/lbstatus ALIVE. All on https://127.0.0.1:9000, verified').
step(graylog, 11, 'create when missing: a global syslog TCP input on port 5140').
step(graylog, 12, 'set the default index set to rotate by size, 2 GB per index, and delete the oldest beyond 20 indices, so logs cannot fill the volume').
step(graylog, 13, 'LDAP login against the sign-on server: ldaps to its guest address port 6636, certificate verified, bind cn=ldapservice,ou=users,dc=ldap,dc=goauthentik,dc=io, search base ou=users,dc=ldap,dc=goauthentik,dc=io, pattern (cn={0}), unique id uid; default role Reader; activate it, and give the operator account the Admin role').
step(graylog, 14, 'last: apply the unattended_upgrades role').

uses_role(graylog, lxc_base).
uses_role(graylog, docker_base).
uses_role(graylog, portainer_agent_retire).
uses_role(graylog, lxc_tls).
uses_role(graylog, rsyslog_forward).
uses_role(graylog, unattended_upgrades).
template_provides(graylog, 'the container runtime with its compose plugin').
setting(graylog, monitoring_enabled, false).
setting(graylog, docker_base_manage_daemon_json, true).
setting(graylog, docker_base_log_driver, local).
setting(graylog, rsyslog_forward_target_host, '127.0.0.1').
setting(graylog, rsyslog_forward_target_port, 5140).
setting(graylog, rsyslog_inbound_enabled, true).
setting(graylog, lxc_tls_step_ca_ip, 'the address of the new CA').
setting(graylog, lxc_tls_step_ca_provisioner, 'homelab-admin').
setting(graylog, lxc_tls_step_ca_provisioner_password, 'from this service\'s secret_variable').
setting(graylog, lxc_tls_root_cert, '/usr/local/share/ca-certificates/homelab-root.crt').

excludes(graylog, 'custom streams, pipelines, dashboards and alerts (added later)').
excludes(graylog, 'container metrics and usage reporting').
excludes(graylog, 'enrolment in vulnerability scanning').
excludes(graylog, 'enrolment as a security agent').
excludes(graylog, 'enrolment in monitoring services').

smoke_test(graylog, 'GET https://$LAB_IP_GRAYLOG_2:9000/api/system/lbstatus with --cacert $REPO_ROOT/certs/homelab-root.pve-lab.crt; require the body ALIVE; use no other variables').

caution(graylog, 'the password secret cannot be changed after the first start').
caution(graylog, 'a full volume blocks writes: keep the retention limit below its size').

open('second pass for log sources: which guests send logs to the new server, and the flows that allow it').
