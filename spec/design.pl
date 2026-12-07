% How the lab is built and operated. These are part of the spec: follow them, do not redesign them.

% requirement(Id, What must be true)
requirement(one_guest,   'create, change or destroy one guest without touching any other').
requirement(guest_group, 'do the same for a group of guests (a tier or a named set), in dependency order').
requirement(stands_alone, 'the new server works with the existing lab switched off').
requirement(zero_trust, 'no guest receives or makes a connection that the spec does not list').

% decision(Id, What is used)
decision(infrastructure, 'Terragrunt over a shared Terraform module: one unit, with its own state, per guest and node').
decision(orchestration,  'scripts/provision.sh runs one or more stacks (--stack, repeatable) or a tier (--tier), on top of Terragrunt').
decision(configuration,  'Terraform creates the guest and its inventory; Ansible configures what is inside it').
decision(secret_hygiene, 'local checks at commit and at push, as described in spec/secrets.pl').
decision(standalone, 'the new server builds its own certificate authority, secrets store, DNS and package cache; it shares the existing VLANs and router (operator 2026-12-07)').

decision(default_deny, 'connections are listed in spec/network.pl; guest and router firewalls block the rest, both directions, from first boot (operator 2026-12-08)').

% meets(Decision, Requirement)
meets(infrastructure, one_guest).
meets(orchestration, guest_group).
meets(secret_hygiene, no_secret_on_github).
meets(standalone, stands_alone).
meets(default_deny, zero_trust).

% reason(Decision, Why)
reason(infrastructure, 'plain Terraform could not work with one container at a time as well as with groups of containers').

% The current phase of this work (operator 2026-12-07).
phase(mock_up, 'code is generated for review, to improve the spec; no smoke tests are run and nothing is deployed').

% accepted(Service, What, Why): a deliberate exception to a general rule, decided by the operator.
accepted(egress, 'built before the certificate authority, so the base role installs the existing lab\'s root certificate on it', 'its own root does not exist yet; run its deploy again afterwards (operator 2026-12-08)').
accepted(openbao, 'the seal key is a file on the node\'s own disk', 'no USB sticks; whoever has the disk has both key and data (operator 2026-12-07)').
accepted(openbao, 'the only spare copy of the seal key and kit is in Bitwarden', 'no offline copy (operator 2026-12-07)').
accepted(step_ca, 'on its first build the base role installs the existing lab\'s root certificate on this guest', 'its own root does not exist yet; the file is only trust and the existing lab need not be running (operator 2026-12-07)').
