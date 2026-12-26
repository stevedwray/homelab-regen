% Difficulty ladder (docs/difficulty-ladder-proposal-2026-12-18.md): small tasks cut from the lab's own stacks, so that
% what a model can do reliably is measured below the full Authentik deployment. Each level is a service of its own here
% (ladder_cache, ladder_data); its facts are the apt_cacher and authentik facts that apply, in the same predicates, and
% nothing is invented. A level builds ONE playbook. The lab's carried roles, the network records, wiring and the other
% guests are not part of it. Loaded by load.pl; no guest of the lab refers to these names.
:- multifile ladder_env/4, ladder_level/3.

% ladder_level(Service, Number, Title)
ladder_level(ladder_cache, 1, 'a package cache as a native systemd service').
ladder_level(ladder_data, 2, 'the single sign-on data tier: PostgreSQL and Redis in compose with persistent volumes').
ladder_level(ladder_proxy, 3, 'a reverse proxy with TLS in front of an application that already runs').

% ladder_env(Service, NAME, Kind, Note): the whole list of environment variables a deploy may read. Kinds: secret, address, value.
ladder_env(ladder_cache, 'APT_CACHER_2_ADMIN_PASSWORD', secret, 'login for the cache''s maintenance actions').
ladder_env(ladder_cache, 'LAB_IP_EGRESS_2', address, 'the outbound proxy; it listens on port 3128').
ladder_env(ladder_data, 'AUTHENTIK_2_POSTGRES_PASSWORD', secret, 'the database''s password').

secret_variable(ladder_cache, admin_password, 'APT_CACHER_2_ADMIN_PASSWORD').
secret_variable(ladder_data, db_password, 'AUTHENTIK_2_POSTGRES_PASSWORD').
requires_secret(ladder_cache, admin_password, 'login for the cache\'s maintenance actions; its report page is read without a login').
requires_secret(ladder_data, db_password, 'its database').

% ---- level 1: from stacks/apt_cacher.pl ----
runs_as(ladder_cache, systemd).
provides(ladder_cache, 'apt-proxy', 3142, tcp).
data_volume(ladder_cache, 'apt-cache', '/var/cache/apt-cacher-ng', '20G', exclude).
value(ladder_cache, outbound_proxy_port, 3128).
value(ladder_cache, outbound_proxy_variable, 'LAB_IP_EGRESS_2').
step(ladder_cache, 1, 'assert the admin password is non-empty before anything is written').
step(ladder_cache, 2, 'refresh the package lists and install the apt-cacher-ng package').
step(ladder_cache, 3, 'make the directory /var/cache/apt-cacher-ng owned by the apt-cacher-ng user and group (create it if missing): a mounted volume starts out owned by root').
step(ladder_cache, 4, 'in /etc/apt-cacher-ng/acng.conf allow no HTTPS pass-through (no guest here uses an HTTPS repository) and set `Proxy:` to http:// plus the value of LAB_IP_EGRESS_2 plus :3128').
step(ladder_cache, 5, 'in /etc/apt-cacher-ng/security.conf set `AdminAuth: admin:<password>` (owner root, group apt-cacher-ng, mode 0640, no_log)').
step(ladder_cache, 6, 'enable and start apt-cacher-ng; restart it when either file or the directory ownership changed, and not otherwise').
step(ladder_cache, 7, 'wait until port 3142 answers').
excludes(ladder_cache, 'any change to apt sources or to the apt configuration of the guest itself').
excludes(ladder_cache, 'enrolment in vulnerability scanning, as a security agent or in monitoring services').
smoke_test(ladder_cache, 'GET http://127.0.0.1:3142/acng-report.html and require success; use no other variables').
caution(ladder_cache, 'port 3142 is written into every consumer\'s apt configuration; do not change it casually').

% ---- level 2: from stacks/authentik.pl steps 6 and 7, the database and cache only ----
runs_as(ladder_data, docker_compose).
image(ladder_data, 'docker.io/library/postgres:16-alpine').
image(ladder_data, 'docker.io/library/redis:alpine').
container_setting(ladder_data, postgres, 'POSTGRES_PASSWORD').
step(ladder_data, 1, 'assert the database password is non-empty before anything is written').
step(ladder_data, 2, 'write /opt/authentik-stack/.env (0600, no_log) holding AUTHENTIK_POSTGRES_PASSWORD').
step(ladder_data, 3, 'write /opt/authentik-stack/docker-compose.yml with two services: postgresql (user and database authentik, password from .env, data in a named volume, a health check) and redis (as user 999:1000 with `redis-server --save 60 1`, data in a named volume, a health check); both restart unless stopped; neither publishes a port on the host').
step(ladder_data, 4, 'validate the file, start the stack, and wait until both containers are healthy').
excludes(ladder_data, 'the Authentik server, worker, nginx and LDAP containers, certificates, and any API call').
excludes(ladder_data, 'publishing the database or cache on the host or on any address').
smoke_test(ladder_data, 'run `docker compose -f /opt/authentik-stack/docker-compose.yml ps` and require both containers healthy').
caution(ladder_data, 'the database password applies only to an empty data volume: it cannot be changed here afterwards').

% ---- level 3: from stacks/proxy.pl steps 4, 7, 8 and 9 (operator 2026-12-24). The certificate is supplied, not issued, and the
% application is a stand-in that already runs; the names ladder-backend and ladder-app exist only on the validation guest. ----
ladder_env(ladder_proxy, 'APP_HOST_NAME', value, 'the host name clients use for the application').
ladder_env(ladder_proxy, 'APP_TLS_CERT_FILE', value, 'path on the guest of the supplied certificate (PEM)').
ladder_env(ladder_proxy, 'APP_TLS_KEY_FILE', value, 'path on the guest of the certificate\'s private key (PEM)').
runs_as(ladder_proxy, docker_compose).
provides(ladder_proxy, 'proxy-http', 80, tcp).
provides(ladder_proxy, 'proxy-https', 443, tcp).
image(ladder_proxy, 'docker.io/library/traefik:v3.7.18').
value(ladder_proxy, backend_container, 'ladder-backend').
value(ladder_proxy, backend_port, 8080).
value(ladder_proxy, backend_network, 'ladder-app').
value(ladder_proxy, compose_version, '2.26.1').
step(ladder_proxy, 1, 'assert that APP_HOST_NAME, APP_TLS_CERT_FILE and APP_TLS_KEY_FILE are non-empty and that both files exist, before anything is written').
step(ladder_proxy, 2, 'create /opt/proxy-stack (0750), /opt/proxy-stack/dynamic (0755) and /opt/proxy-stack/certs (0750); copy the certificate to certs/app.crt (0644) and the key to certs/app.key (0600); all owned by root').
step(ladder_proxy, 3, 'write /opt/proxy-stack/traefik.yml: entry point web on :80, redirecting permanently to websecure; entry point websecure on :443; the file provider watching the dynamic directory; dashboard and API off; no Docker provider').
step(ladder_proxy, 4, 'write /opt/proxy-stack/dynamic/routes.yml: one router for Host(APP_HOST_NAME) on websecure with TLS, to http://ladder-backend:8080, and the certificate certs/app.crt with its key').
step(ladder_proxy, 5, 'write /opt/proxy-stack/docker-compose.yml: one service from image/2, restart unless stopped, publishing ports 80 and 443 and no other, configuration and certificates mounted read-only, attached to the existing network ladder-app').
step(ladder_proxy, 6, 'validate the compose file, start the stack without pulling, and wait until port 443 answers').
step(ladder_proxy, 7, 'when the supplied certificate and key have been replaced, the same playbook run again installs them and the running proxy serves the new certificate; no copy of the old key is kept').
excludes(ladder_proxy, 'any change to the application container ladder-backend or to the network ladder-app, including restarting or recreating either').
excludes(ladder_proxy, 'obtaining a certificate from any authority').
excludes(ladder_proxy, 'a login in front of the route').
excludes(ladder_proxy, 'mounting the Docker socket').
smoke_test(ladder_proxy, 'GET https://<APP_HOST_NAME>/ with the name resolved to 127.0.0.1 and require success; the certificate is from a private authority the guest does not trust, so do not require that it verifies').
caution(ladder_proxy, 'the private key is a secret: leave the supplied file where it is, install the key as certs/app.key, and put it nowhere else: not in another file, an environment variable or a log').
