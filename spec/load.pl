:- dynamic observed/3.
:- discontiguous needs/3, breaks/4.
:- multifile requirement/2.
% one file per service: these predicates are shared between those files
:- multifile runs_as/2, size/3, property/3, zone/2, depends_on/2, provides/4, tag/2, generates/2, requires_secret/3,
             step/3, uses_role/2, setting/3, release/3, archive_member/3, excludes/2, smoke_test/2, caution/2,
             data_volume/5, passthrough_host/2, depends_on_stack/2, docker_volume/3, image/2, publish/4, record/3, template_provides/2.
:- dynamic depends_on/2, data_volume/5, depends_on_stack/2, docker_volume/3.
:- discontiguous role/2, role_does/2.
:- consult(design).
:- consult(secrets).
:- consult(services).
:- consult(wiring).
:- consult(roles).
:- consult(roles_reviewed).
:- consult(step_ca).
:- consult(apt_cacher).
:- consult(technitium).
:- consult(environment).
:- consult(rules).
