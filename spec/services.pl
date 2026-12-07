% The critical infrastructure: what exists and what each needs. Hand-written; this is the intended design, not a reading of any code.
% service(Name, Kind, Job)
service(egress,     outbound,      'filtering proxy for traffic to the internet').
service(step_ca,    certificate,   'internal certificate authority').
service(openbao,    secrets,       'secrets store').
service(technitium, dns,           'authoritative DNS for the lab zone').
service(apt_cacher, package_cache, 'package cache').
service(proxy,      ingress,       'reverse proxy (Traefik)').
service(harbor,     registry,      'container registry and pull-through cache').
service(authentik,  sso,           'single sign-on').
service(graylog,    logging,       'log collection').
service(ci_runner,  build,         'scheduled jobs').

% stack_name(Service, Name): the directory name used in stack.yaml depends_on.
stack_name(S, N) :- value(S, stack, N).

% needs(Consumer, Provider, Why): building Consumer fails unless Provider is already up.
% Taken from each guest's depends_on/2, plus its secrets. Do not list dependencies here a second time.
needs(S, P, stack)         :- depends_on(S, P).
needs(S, openbao, secrets) :- service(S, _, _), S \== openbao.

pulls_images(S) :- member(S, [technitium, proxy, authentik, graylog]).

% attached_later(Consumer, Provider, Why): comes up without it; attached on a second pass. soft: optional with a fallback.
attached_later(S, harbor, image_pull) :- pulls_images(S).
attached_later(harbor, authentik, oidc).
attached_later(openbao, authentik, oidc).
attached_later(graylog, authentik, ldap).
attached_later(S, graylog, log_forwarding) :- service(S, _, _), S \== graylog.
soft_need(S, apt_cacher, packages) :- service(S, _, _), S \== apt_cacher.

% exception(Id, Text) and breaks(Id, Consumer, Provider, Why): how the first build gets past a cycle.
exception(e1, 'seed secrets: step-ca and OpenBao start from the environment\'s own bootstrap kit, not from OpenBao').
exception(e2, 'temporary image source: the first pass pulls from the public registries; the lab\'s registry is built later and guests re-pull').
breaks(e1, step_ca, openbao, secrets).
breaks(e1, egress, openbao, secrets).     % it has none; it is simply first

% environment_item(Name, input|generated, Rule): what a new environment supplies or creates, and never inherits.
environment_item(root_certificate, generated, 'step-ca makes its own root; it is distributed afterwards; never copy another environment\'s').
environment_item(bootstrap_kit, input, 'the environment\'s own tokens, passwords and recovery key').
environment_item(public_domain, input, 'never default to another environment\'s name; a missing value must fail').
