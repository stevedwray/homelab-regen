% The critical infrastructure: what exists and what each needs. Hand-written; this is the intended design, not a reading of any code.
% service(Name, Kind, Job)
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
stack_name(apt_cacher, 'apt-cacher-stack').

% needs(Consumer, Provider, Why): building Consumer fails unless Provider is already up.
needs(S, openbao, secrets)       :- service(S, _, _), S \== openbao.
needs(S, step_ca, certificate)   :- service(S, _, _), S \== step_ca.
needs(S, technitium, dns)        :- member(S, [authentik, ci_runner, graylog, harbor, proxy]).
needs(S, harbor, image_pull)     :- pulls_images(S).
needs(S, proxy, registry_name)   :- pulls_images(S), S \== proxy.
needs(harbor, proxy, registry_name).
needs(S, technitium, registry_name) :- pulls_images(S), S \== technitium.

pulls_images(S) :- member(S, [technitium, proxy, authentik, graylog]).

% attached_later(Consumer, Provider, Why): comes up without it; attached on a second pass. soft: optional with a fallback.
attached_later(harbor, authentik, oidc).
attached_later(graylog, authentik, ldap).
attached_later(S, graylog, log_forwarding) :- service(S, _, _), S \== graylog.
soft_need(S, apt_cacher, packages) :- service(S, _, _), S \== apt_cacher.

% exception(Id, Text) and breaks(Id, Consumer, Provider, Why): how the first build gets past a cycle.
exception(e1, 'seed secrets: step-ca and OpenBao start from the environment\'s own bootstrap kit, not from OpenBao').
exception(e2, 'temporary image source: the first pass pulls from a temporary source; the real registry is built later and guests re-pull').
breaks(e1, step_ca, openbao, secrets).
breaks(e2, S, harbor, image_pull) :- pulls_images(S).
breaks(e2, S, proxy, registry_name) :- needs(S, proxy, registry_name).
breaks(e2, S, technitium, registry_name) :- needs(S, technitium, registry_name).

% environment_item(Name, input|generated, Rule): what a new environment supplies or creates, and never inherits.
environment_item(root_certificate, generated, 'step-ca makes its own root; it is distributed afterwards; never copy another environment\'s').
environment_item(bootstrap_kit, input, 'the environment\'s own tokens, passwords and recovery key').
environment_item(public_domain, input, 'never default to another environment\'s name; a missing value must fail').
