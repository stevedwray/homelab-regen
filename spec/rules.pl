% Questions you can ask of the spec.

% needs, ignoring the given exceptions
need_after(Es, A, B) :- distinct(A-B, (needs(A, B, W), \+ (member(E, Es), breaks(E, A, B, W)))).

% build_order(Exceptions, Layers): each layer can be built in parallel. Fails when a cycle remains.
build_order(Es, Layers) :- findall(S, service(S, _, _), All), layer(Es, All, Layers).
layer(_, [], []) :- !.
layer(Es, Left, [L|Ls]) :-
    findall(S, (member(S, Left), \+ (need_after(Es, S, P), member(P, Left))), L0), L0 \== [], sort(L0, L),
    subtract(Left, L, Rest), layer(Es, Rest, Ls).
build_order(Layers) :- build_order([e1, e2], Layers).

% before(Service, Providers): everything that must be up first (first pass)
before(S, Ps) :- setof(P, reaches([e1, e2], S, P), Ps), !.
before(_, []).
reaches(Es, A, B) :- walk(Es, A, [A], B).
walk(Es, A, Seen, B) :- need_after(Es, A, C), \+ memberchk(C, Seen), (B = C ; walk(Es, C, [C|Seen], B)).

% blocked_without(Provider, Consumers): who cannot be built or rebuilt while Provider is down
blocked_without(P, Cs) :- setof(C, K^J^(service(C, K, J), reaches([], C, P)), Cs), !.
blocked_without(_, []).

% second_pass(Consumer, Provider): attached after the first build
second_pass(A, B) :- member(E, [e1, e2]), breaks(E, A, B, _).
second_pass(A, B) :- attached_later(A, B, _).

% address_taken(Address, Service): within this spec only. The live lab is checked by the reviewer.
address_taken(Addr, S) :- value(S, address, Addr).

% mismatch(Service, Key, Expected, Got): generated code against the spec; observed/3 comes from check.py
expected(S, K, V) :- size(S, K, V).
expected(S, K, V) :- property(S, K, V).
expected(S, vmid, V) :- value(S, vmid, V).
expected(S, hostname, V) :- value(S, hostname, V).
expected(S, ansible_playbook, V) :- value(S, playbook, V).
expected(S, template_name, V) :- value(S, template_name, V).
expected(S, zone, V) :- zone(S, V).
expected(S, depends_on, N) :- depends_on(S, P), stack_name(P, N).
expected(S, depends_on, N) :- depends_on_stack(S, N).
expected(S, docker_volume, Size-Backup) :- docker_volume(S, Size, Backup).
expected(S, provides, N-P-Proto) :- provides(S, N, P, Proto).
expected(S, data_volume, Path-Size-Backup) :- data_volume(S, _, Path, Size, Backup).
mismatch(S, K, V, Got) :-
    expected(S, K, V), once(observed(S, _, _)), \+ observed(S, K, V),
    ( setof(G, observed(S, K, G), Got) -> true ; Got = missing ).

% borrowed(Service, Key, Name): a value that points at the existing lab. A standalone guest has none.
existing_lab(lab_ip_step_ca).
existing_lab(lab_ip_openbao).
existing_lab(lab_ip_technitium).
existing_lab(lab_ip_technitium_tiny).
existing_lab(lab_ip_apt_cacher).
existing_lab(lab_ip_portainer).
existing_lab(lab_ip_graylog).
existing_lab(lab_ip_proxy).
existing_lab(lab_ip_harbor).
existing_lab(lab_ip_authentik).
existing_lab(lab_ip_ci_runner).
borrowed(S, K, V) :- value(S, K, V), existing_lab(V).

% runs_role(Service, Role): the roles that actually run, after the service's switches
runs_role(S, R) :- uses_role(S, R).
runs_role(S, I) :- uses_role(S, R), includes(R, I, Switches), \+ (member(W, Switches), setting(S, W, false)).

% forbidden_read(Service, Role, EnvName): a role that runs would read a variable this service must never read
forbidden_read(S, R, V) :- runs_role(S, R), role_reads(R, V, _), forbidden_variable(S, V).
forbidden_read(S, R, V) :- runs_role(S, R), role_default_reads(R, V, Var), forbidden_variable(S, V), \+ setting(S, Var, _).
