:- dynamic observed/3.
:- discontiguous needs/3, breaks/4.
:- multifile open/1.
:- multifile requirement/2.
% one file per service: these predicates are shared between those files
:- multifile runs_as/2, size/3, property/3, zone/2, depends_on/2, provides/4, tag/2, generates/2, requires_secret/3,
             step/3, uses_role/2, setting/3, release/3, archive_member/3, excludes/2, smoke_test/2, caution/2,
             data_volume/5, passthrough_host/2, depends_on_stack/2, docker_volume/3, image/2, publish/4, record/3, template_provides/2,
             checksum/4, host_mount/4, file_content/3, policy/3, auth_role/4.
:- multifile store_entry/3, route/4, operator_step/2.
% each guest's values, in environment/<service>.pl:
%   value(Service, Key, Value)
%   flow_in(Service, From, ProvidedService, Why): the only inbound connections to allow
%   flow_status(Service, From, ProvidedService, Status): what the record's status field must say. 'proposed' means the
%     operator has not approved it; the target repository rejects it, which is intended while this is a mock-up
%   secret_variable(Service, Secret, EnvName): this guest's own variables
%   forbidden_variable(Service, EnvName): another guest's; the code must never read it
%   secret_entry(Service, Entry)
:- multifile value/3, flow_in/4, flow_status/4, secret_variable/3, forbidden_variable/2, secret_entry/2.
:- dynamic depends_on/2, data_volume/5, depends_on_stack/2, docker_volume/3.
:- discontiguous role/2, role_does/2.
:- consult(design).
:- consult(secrets).
:- consult(bootstrap).
:- consult(node).
:- consult(services).
:- consult(wiring).
:- consult(roles).
:- consult(roles_reviewed).
% one design file and one values file per guest; a new file is picked up without editing this one
:- prolog_load_context(directory, D), forall(member(Sub, [stacks, environment]),
     (atomic_list_concat([D, '/', Sub, '/*.pl'], P), expand_file_name(P, Fs), consult(Fs))).
:- consult(rules).
