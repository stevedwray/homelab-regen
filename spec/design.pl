% How the lab is built and operated. These are part of the spec: follow them, do not redesign them.

% requirement(Id, What must be true)
requirement(one_guest,   'create, change or destroy one guest without touching any other').
requirement(guest_group, 'do the same for a group of guests (a tier or a named set), in dependency order').

% decision(Id, What is used)
decision(infrastructure, 'Terragrunt over a shared Terraform module: one unit, with its own state, per guest and node').
decision(orchestration,  'scripts/provision.sh runs one or more stacks (--stack, repeatable) or a tier (--tier), on top of Terragrunt').
decision(configuration,  'Terraform creates the guest and its inventory; Ansible configures what is inside it').
decision(secret_hygiene, 'local checks at commit and at push, as described in spec/secrets.pl').

% meets(Decision, Requirement)
meets(infrastructure, one_guest).
meets(orchestration, guest_group).
meets(secret_hygiene, no_secret_on_github).

% reason(Decision, Why)
reason(infrastructure, 'plain Terraform could not work with one container at a time as well as with groups of containers').

% The current phase of this work (operator 2026-12-07).
phase(mock_up, 'code is generated for review, to improve the spec; no smoke tests are run and nothing is deployed').

% accepted(Service, What, Why): a deliberate exception to a general rule, decided by the operator.
accepted(S, 'the base role installs the existing lab\'s root certificate on this guest', 'a guest built inside the existing lab may be given its root as ordinary trust (operator 2026-12-07)') :-
    service(S, _, _).
