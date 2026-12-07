% The first secrets of a new, standalone server: what exists before the store does, and how the store is filled.
% Decisions by the operator, 2026-12-07.

% kit(Item, Why): the bootstrap kit. Everything needed to rebuild the store itself, kept outside it.
kit(proxmox_api_token,       'create guests').
kit(guest_root_password,     'create guests').
kit(ca_passwords,            'the certificate authority is built before the store').
kit(seal_key,                'the only spare copy: without it the data and every snapshot are unreadable').
kit(recovery_key,            'obtain a root token when no login works').
kit(breakglass_credentials,  'the same').
kit(local_admin_password,    'the operator\'s login until single sign-on is proven').

kit_rule('lives in one place besides the node: a Bitwarden secure note of its own, separate from the existing lab\'s').
kit_rule('generated values are shown once on the terminal for the operator to copy into the note; never written to a file or log').
kit_rule('never in Git, and never read by a deploy once the store is up').
kit_rule('updated whenever one of its values is rotated').
kit_rule('nothing is copied from the existing lab; an outside token the new server needs is created new').

% bootstrap(Order, Who, What)
bootstrap(1, script,   'on the operator\'s workstation, generate the seal key and the passwords needed before the store exists').
bootstrap(2, operator, 'save them in the Bitwarden note, and put the seal key on the node: root-owned directory, key readable only by the guest\'s mapped service user').
bootstrap(3, operator, 'build the certificate authority, then the store, loading the kit into one shell only').
bootstrap(4, operator, 'attach the key directory to the guest read-only and run the store\'s deploy again so it starts').
bootstrap(5, operator, 'initialise the store once; add the recovery key to the note').
bootstrap(6, script,   'with the root token: mount KV v2 at kv/, write the policies and read-only deploy roles, enable the local admin login, create breakglass').
bootstrap(7, script,   'for every name in the manifest: take the value already in the kit, else generate one, else ask for it (outside tokens). Never print it, never replace a value already stored').
bootstrap(8, operator, 'issue the deploy and breakglass credentials by hand, so they never appear in tool output; then revoke the root token').
bootstrap(9, operator, 'after single sign-on works and has written a secret: remove the local admin login').

% store_rule(Rule)
store_rule('one entry per service, field names equal to the environment variable names; the manifest lists names only').
store_rule('deploy identities read only, and are limited to the workstation\'s network; agents get nothing else').
store_rule('the local admin login is for the operator only, limited to the workstation\'s network').
store_rule('a deploy fails when a value is missing or empty').
store_rule('snapshots are taken nightly and after writes, by an identity that can do nothing else').

% open(Question): not decided; list as a gap, do not choose.
open('where the new server\'s snapshots are written, which must not be next to the seal key').
open('the name of the new node').
