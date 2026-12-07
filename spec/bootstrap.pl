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
bootstrap(8, operator, 'issue the deploy and breakglass credentials by hand, so they never appear in tool output; then revoke the root token; last, start openbao-snapshot@postwrite on the guest and check a snapshot file appears. The seed script writes before any snapshot identity exists, so this takes the first one; later writes use the carried write tool, which starts it').
bootstrap(9, operator, 'after single sign-on works and has written a secret: remove the local admin login').

% store_rule(Rule)
store_rule('one entry per service, field names equal to the environment variable names; the manifest lists names only').
store_rule('deploy identities read only, and are limited to the workstation\'s network; agents get nothing else').
store_rule('the local admin login is for the operator only, limited to the workstation\'s network').
store_rule('a deploy fails when a value is missing or empty').
store_rule('every value the scripts generate (kit passwords, the local admin password, generated entries) is marker/1 followed by random URL-safe text; the seal key is noted as marker/1 followed by its base64, and the marker is removed before decoding. Values issued by others (API tokens, recovery key, secret IDs) cannot be marked').
store_rule('the manifest is JSON: entries maps a KV path to {"fields": [names]}; profiles maps pve-lab to {"auth": "approle", "role": "deploy-pve-lab", "entries": [paths]}. The entries are store_entry/3').
store_rule('the seal key is 32 random bytes in a binary file; the kit holds it as base64 text, and the operator decodes it straight into the file on the node').
store_rule('the key file is named <seal key id>.key, mode 0400, owned by the host id that maps to the guest\'s openbao user (100000 plus the id read in the guest)').
store_rule('the scripts use the HTTPS API with certs/homelab-root.pve-lab.crt and the root token from BAO_TOKEN; they never turn certificate checks off').
store_rule('configure: KV v2 with max_versions 20; check the file/ audit device exists (declared in the configuration); enable approle and userpass only; write policy/3 and auth_role/4. Safe to re-run').
store_rule('seed: read each entry, add only missing fields, write with check-and-set on the version read').
store_rule('snapshots are taken nightly and after writes, by an identity that can do nothing else').

% open(Question): not decided; list as a gap, do not choose. Snapshots go to the node's own NAS folder (node.pl).
