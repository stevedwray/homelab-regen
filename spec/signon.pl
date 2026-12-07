% Sign-on wiring (operator 2026-12-08). A SECOND PASS: every service comes up with its local administrator first.

% signon_app(Slug, Consumer, RedirectURIs): an OpenID Connect application on the sign-on server.
signon_app(openbao,  openbao, ['https://vault.<public domain>/ui/vault/auth/oidc/oidc/callback', 'http://localhost:8250/oidc/callback']).
signon_app(registry, harbor,  ['https://registry.<public domain>/c/oidc/callback']).

% signon_step(Order, Service, What)
signon_step(1, authentik, 'through the API, creating only what is missing: for each signon_app/3 a confidential OAuth2 provider with exactly those redirect addresses, client id equal to the slug, client secret from the consumer\'s oidc_client_secret, a signing key set, scopes openid, profile, email and offline_access, and an application with that slug').
signon_step(2, authentik, 'bind each of those applications to group homelab-admins: nobody else may sign in').
signon_step(3, authentik, 'require a second factor (passkey or TOTP) at sign-in for members of homelab-admins and for superusers: an authenticator validation stage in the default authentication flow, bound by a policy for those accounts, that makes them enrol one when they have none').
signon_step(4, operator,  'sign in to https://auth.<public domain> as the operator account and as the built-in administrator, and enrol a second factor for each').
signon_step(5, openbao,   'a re-runnable configure script the operator runs with their local admin login: enable the oidc method; discovery address https://auth.<public domain>/application/o/openbao/, client id and secret; role homelab-admin: user claim preferred_username, groups claim groups bound to homelab-admins, policy openbao-admin, token life 1h, redirect addresses from signon_app/3').
signon_step(6, harbor,    'run the registry deploy again with sign-on on: harbor_postconfigure_oidc_enabled true, endpoint https://auth.<public domain>/application/o/registry/, client id registry and its secret, certificate checks on, admin group homelab-admins').
signon_step(7, operator,  'prove both logins, then remove the store\'s local admin login (bootstrap/3 step 9)').

% signon_rule(Rule)
signon_rule('consumers reach the sign-on server by its public name, through the reverse proxy').
signon_rule('it needs the production certificate directory: the consumers do not trust staging certificates').
signon_rule('each client secret is generated once by the store\'s seed script and read by both ends; it is never printed').
signon_rule('the registry\'s built-in administrator stays as its local recovery login; automation keeps using it and robot accounts').
signon_rule('the reverse proxy runs no sign-on check: every published service has its own login (operator 2026-12-08)').
signon_rule('the log server\'s directory login stays password only: a directory bind has no second factor').
