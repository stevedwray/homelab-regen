% Who talks to whom. The ONE source for connection records and firewall rules; nothing connects unless it is listed here.
% Zero trust (operator 2026-12-08): blocked in BOTH directions unless listed, from the guest's first boot, on the guest
% firewall AND the router.

% connects(From, To, Protocol, Port, When, Why)
%   From/To: a service, node (the Proxmox node), workstation, router (the zone gateway), or internet(Set) as a destination (external/2).
%   When: deploy (only while building or changing the guest) | run (also in normal operation).
% Replies to an allowed connection are allowed.

:- discontiguous connects/6, fetches/4.

% every guest
connects(workstation, S, tcp, 22, deploy, 'configuration management') :- guest(S).
connects(S, router, udp, 53, run, 'name resolution') :- guest(S).
connects(S, router, tcp, 53, run, 'name resolution') :- guest(S).
connects(S, apt_cacher, tcp, 3142, run, 'packages and security updates') :- guest(S), \+ property(S, apt_cacher_host, ''), S \== apt_cacher.

% certificates from the lab's own authority
connects(S, step_ca, tcp, 443, run, 'certificate issue and renewal') :- member(S, [openbao, technitium, harbor, authentik, graylog]).

% logs (second pass: logging.pl)
connects(S, graylog, tcp, 514, run, 'logs') :- guest(S), S \== graylog.
connects(node, graylog, tcp, 514, run, 'node and firewall logs').

% sign-on (second pass: signon.pl): the issuer's public name resolves to the reverse proxy
connects(S, proxy, tcp, 443, run, 'single sign-on') :- signon_app(_, S, _).

% the operator and deploy calls
connects(workstation, step_ca, tcp, 443, run, 'health check').
connects(workstation, openbao, tcp, 8200, run, 'deploys read secrets; the operator writes them').
connects(workstation, technitium, Pr, P, run, 'checks and the web page') :- member(Pr-P, [udp-53, tcp-53, tcp-53443]).
connects(workstation, apt_cacher, tcp, 3142, run, 'health check').
connects(workstation, egress, tcp, 3128, run, 'health check; no hosts are allowed from the workstation, so every request is refused').
connects(workstation, proxy, tcp, P, run, 'the operator\'s browser') :- member(P, [80, 443]).
connects(workstation, harbor, tcp, 443, run, 'configuration calls and checks').
connects(workstation, authentik, tcp, 443, run, 'configuration calls and checks').
connects(workstation, graylog, tcp, 9000, run, 'health check').

% DNS
connects(router, technitium, Pr, 53, run, 'the router forwards the lab\'s own domains') :- member(Pr, [udp, tcp]).

% between guests
connects(proxy, openbao, tcp, 8200, run, 'web interface route').
connects(proxy, harbor, tcp, 443, run, 'registry route').
connects(proxy, authentik, tcp, 443, run, 'sign-on route').
connects(proxy, graylog, tcp, 9000, run, 'logs route').
connects(proxy, technitium, tcp, 53443, deploy, 'publish the public names').
connects(graylog, authentik, tcp, 6636, run, 'directory logins').
connects(ci_runner, proxy, tcp, 443, run, 'pull and push by the registry name').
connects(ci_runner, harbor, tcp, 443, deploy, 'create the push account and retention').

% to the internet: web traffic only through the outbound proxy
% fetches(Guest, Set, When, Why): which external sets a guest may reach, through egress.
connects(S, egress, tcp, 3128, W, 'allowed internet hosts') :-
    guest(S), S \== egress, distinct(S, fetches(S, _, _, _)), (fetches(S, _, run, _) -> W = run ; W = deploy).
connects(egress, internet(Set), tcp, P, run, 'on behalf of the guests allowed this set') :-
    distinct(Set, (fetches(S, Set, _, _), S \== egress)), member(P, [80, 443]).
connects(egress, internet(debian), tcp, P, run, 'its own packages') :- member(P, [80, 443]), \+ (fetches(S, debian, _, _), S \== egress).

% proxy_allow(Guest, Source address, Host): the outbound proxy's whole allow list.
proxy_allow(S, Address, Host) :- distinct(S-Host, (fetches(S, Set, _, _), external(Set, Hosts), is_list(Hosts), member(Host, Hosts))), value(S, address, Address).

% The same list once images come from the lab's registry (operator 2026-12-08): build-time hosts are removed.
proxy_allow_second_pass(S, Address, Host) :-
    distinct(S-Host, (fetches(S, Set, run, _), external(Set, Hosts), is_list(Hosts), member(Host, Hosts))), value(S, address, Address).

% every dependency the proxy creates
depends_on(S, egress) :- value(S, stack, _), S \== egress, distinct(S, fetches(S, _, _, _)).

debian_direct(S) :- value(S, stack, _), S \== egress, (property(S, apt_cacher_host, '') ; S == apt_cacher).
fetches(S, debian, run, 'packages and security updates: no package cache for this guest') :- debian_direct(S).
connects(proxy, internet(public_dns), Pr, 53, run, 'check the certificate challenge record') :- member(Pr, [udp, tcp]).

fetches(S, github, deploy, 'pinned release downloads') :- member(S, [step_ca, openbao, technitium, harbor, authentik, graylog]).
fetches(S, dockerhub, deploy, 'container images (first pass, exception e2)') :- member(S, [technitium, proxy, authentik, graylog, harbor]).
fetches(authentik, ghcr, deploy, 'container images (first pass, exception e2)').
fetches(harbor, Set, run, 'pull-through cache and vulnerability database') :- member(Set, [dockerhub, ghcr]).   % operator 2026-12-08
fetches(proxy, letsencrypt, run, 'certificates').
fetches(proxy, cloudflare_api, run, 'certificate challenge records').

% ---- where each guest sets the outbound proxy ----
% proxy_url(URL) and no_proxy(List) are the values; proxy_use(Guest, Place, How) says where they are written.
% Use the addresses from the inventory or env file in generated code, never these literals.
proxy_url(URL) :- value(egress, address, A), format(atom(URL), 'http://~w:3128', [A]).
% Python ignores address ranges here, so every lab address is listed; '.<public domain>' covers the public names.
no_proxy(['127.0.0.1', localhost, '.<public domain>'|Addresses]) :- findall(A, (guest(S), value(S, address, A)), Addresses).

proxy_use(S, apt, 'before the first package task, write /etc/apt/apt.conf.d/02egress setting Acquire::http::Proxy and Acquire::https::Proxy to the proxy (not 01proxy: the base role removes that file)') :-
    distinct(S, debian_direct(S)).
proxy_use(apt_cacher, package_cache_upstream, 'set `Proxy:` in acng.conf to the proxy, so the cache fetches through it').
proxy_use(S, downloads, 'set environment http_proxy, https_proxy and no_proxy on each task that downloads from the internet, and on the entry of each role that does (lxc_tls, harbor_installer); never on the whole play') :-
    distinct(S, fetches(S, github, _, _)).
proxy_use(S, container_runtime, 'set docker_base_daemon_extra to {"proxies": {"http-proxy": ..., "https-proxy": ..., "no-proxy": ...}} (needs docker_base_manage_daemon_json true)') :-
    distinct(S, (member(Set, [dockerhub, ghcr]), fetches(S, Set, _, _), runs_as(S, docker_compose))).
proxy_use(proxy, application, 'give the Traefik container HTTPS_PROXY and NO_PROXY in its compose environment, for Let\'s Encrypt and Cloudflare; NO_PROXY holds every backend address, or routes would be sent to the proxy').
proxy_use(harbor, application, 'set harbor_installer_http_proxy, harbor_installer_https_proxy and harbor_installer_no_proxy (carried_fix/2), so the pull-through cache and the vulnerability database work').

% external(Set, Host names). any_host: the protocol and port are the limit.
external(debian,         ['deb.debian.org', 'security.debian.org']).
external(github,         ['github.com', 'objects.githubusercontent.com', 'release-assets.githubusercontent.com']).
external(dockerhub,      ['hub.docker.com', 'registry-1.docker.io', 'auth.docker.io', 'production.cloudflare.docker.com']).
external(ghcr,           ['ghcr.io', 'pkg-containers.githubusercontent.com']).
external(letsencrypt,    ['acme-v02.api.letsencrypt.org', 'acme-staging-v02.api.letsencrypt.org']).
external(cloudflare_api, ['api.cloudflare.com']).
external(public_dns,     any_host).

% ---- derived: do not write these by hand ----
guest(S) :- value(S, stack, _).
endpoint_zone(workstation, lan) :- !.
endpoint_zone(node, lan) :- !.
endpoint_zone(internet(_), internet) :- !.
endpoint_zone(S, Z) :- zone(S, Z).

% allowed_in(Guest, From, Protocol, Port, When, Why) and allowed_out: the guest firewall, default deny both ways.
allowed_in(G, From, Pr, P, W, Why) :- guest(G), connects(From, G, Pr, P, W, Why).
allowed_out(G, To, Pr, P, W, Why) :- guest(G), connects(G, To, Pr, P, W, Why).

% router_rule(From, To, Protocol, Port): connections that cross zones and so need a router rule. The router_ end is the
% router itself (its input rules). Everything else between zones is dropped.
router_rule(From, To, Pr, P) :- distinct(From-To-Pr-P, (connects(From, To, Pr, P, _, _), crosses(From, To))).
crosses(router, _) :- !, fail.
crosses(_, router) :- !.
crosses(From, To) :- endpoint_zone(From, A), endpoint_zone(To, B), A \== B.

% flow_in/4 and flow_status/4: the target repository's connection records (inbound side).
flow_in(D, From, Name, Why) :- guest(D), connects(S, D, Pr, P, _, Why), source_name(S, From), port_name(D, Pr, P, Name).
flow_status(D, From, Name, proposed) :- flow_in(D, From, Name, _).
source_name(workstation, workstation) :- !.
source_name(node, 'host-pve-lab') :- !.
source_name(router, router) :- !.
source_name(S, H) :- value(S, hostname, H).
port_name(D, Pr, P, N) :- (provides(D, N, P, Pr) -> true ; format(atom(N), '~w/~w', [Pr, P])).

% rule(network, What)
network_rule('every guest\'s firewall drops inbound and outbound by default; only allowed_in and allowed_out are open').
network_rule('the rules are in force before the guest is first configured: created, rules applied, then provisioned').
network_rule('every guest\'s firewall also turns on address and MAC filtering, so a guest cannot send as another: the outbound proxy trusts the source address').
network_rule('generated from these facts, never edited by hand').
network_rule('a guest uses the outbound proxy for apt (when it has no package cache), downloads, container pulls and certificate services; nothing else reaches the internet except the DNS queries listed').
network_rule('a playbook sets the proxy for its download tasks and writes it where the service needs it; lab addresses are never sent through the proxy').
network_rule('where to set it, guest by guest, is proxy_use/3; the values are proxy_url/1 and no_proxy/1').
network_rule('first pass: the outbound proxy allows proxy_allow/3. Second pass: proxy_allow_second_pass/3; rebuilding a guest then means going back to the first list for that deploy').
network_rule('a when value of deploy marks a rule that could be closed outside a deploy; until that is automated it stays open').
network_rule('the router gets the matching rules from router_rule/4, and drops the rest between these zones; a router change is applied by the operator').

% Decided (operator 2026-12-08): by a filtering forward proxy, stacks/egress.pl.
