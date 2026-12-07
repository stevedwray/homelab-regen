% Log forwarding to the new log server (operator 2026-12-08). A SECOND PASS: the log server is built last, so every
% guest comes up first without forwarding, and its playbook is run again afterwards.

% log_source(Source, Kind, How): Source is a guest or node. Kind: system | file | container.
log_source(S, system, 'apply rsyslog_forward with rsyslog_forward_target_host from the new log server\'s variable (value(graylog, address_variable, V)), port 514, and only when that variable is set') :-
    value(S, stack, _), S \== graylog.
log_source(graylog, system, 'already forwards itself: it applies rsyslog_forward as the relay (step 4)').
log_source(egress, file, 'a second access_log line in the proxy configuration sends every request and refusal to syslog (facility local5, tag squid)').
log_source(openbao, file, 'rsyslog reads /var/log/openbao/audit.log with imfile, tag openbao-audit, from /etc/rsyslog.d/60-openbao-audit.conf').
log_source(harbor, file, 'rsyslog reads /var/log/harbor/*.log with imfile, tag harbor: the registry\'s containers write there, not to the runtime\'s log driver').
log_source(S, container, 'apply rsyslog_forward BEFORE docker_base; when the log server variable is set use docker_base_log_driver syslog, otherwise local; recreate the containers after the change') :-
    member(S, [technitium, proxy, authentik]).
log_source('pve-lab', system, 'the node applies rsyslog_forward with the same target and port').
log_source('pve-lab', file, 'rsyslog on the node reads /var/log/pve-firewall.log with imfile, tag pve-firewall: refused connections are recorded there, not in syslog').

% log_rule(Rule)
log_rule('never use the forwarding role\'s default target: it is the existing lab\'s log server').
log_rule('while the log server variable is empty a deploy installs no forwarding, and removes none that exists').
log_rule('audit lines are long: set maxMessageSize 64k before any input loads, on the openbao guest and on the log server\'s relay, and check with rsyslogd -N1').
log_rule('every guest firewall logs what it refuses, inbound and outbound').
log_rule('the router sends nothing to the new log server (operator 2026-12-08)').
log_rule('forwarding is plain syslog over TCP, as the forwarding role does it today').
