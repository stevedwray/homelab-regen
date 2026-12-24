"""What a failed acceptance test says to the model: behaviour only, no test internals, no expected values, no evaluator version."""

L1 = {
    "package": "The package apt-cacher-ng is installed.",
    "service": "The apt-cacher-ng service is enabled and running.",
    "report": "The cache's report page is served on port 3142.",
    "admin_login": "A maintenance action of the cache is refused without the admin login and with a wrong password, and accepted with the right one.",
    "no_passthrough": "A client cannot tunnel a connection to a host on port 443 through the cache.",
    "config": "The cache's configuration names the outbound proxy exactly once with the value the task gives, and sets no HTTPS pass-through.",
    "secret_files": "security.conf is owned by root, group apt-cacher-ng, mode 0640 and holds the admin login; the password is in no other file and in no process argument.",
    "data_dir": "The cache's data directory exists and belongs to the apt-cacher-ng user and group.",
    "no_extras": "The cache's port is the only new listening port.",
    "rotation": "After the admin password is changed and the playbook is run again, the new password is accepted, the old one is refused, and the service has been restarted.",
}

L2 = {
    "containers": "Exactly two containers exist, PostgreSQL and Redis, both running and healthy.",
    "db_login": "The user authentik can sign in to the database authentik over the network with the password from the environment.",
    "db_wrong_password": "A wrong password is refused by the database server itself.",
    "redis": "Redis answers, saves its data after 60 seconds with at least one change, and runs as user 999 and group 1000.",
    "no_published_ports": "Neither container publishes a port on the host, and nothing on the host listens on the database or cache ports.",
    "secret_files": ".env is owned by root with mode 0600 and holds the database password; the compose file does not contain it; it is in no other file and in no process argument.",
    "volumes": "The database's data directory and the cache's data directory are each a named volume.",
    "restart_policy": "Both containers restart unless stopped.",
    "persistence": "Data written to both survives the stack being taken down (without removing volumes) and brought up again from its compose file.",
}

L3 = {
    "https_trust": "HTTPS for the application's host name uses the supplied certificate, so a client that trusts its authority can verify it.",
    "routing": "The application's page is served over HTTPS for its host name.",
    "unknown_host": "A request over HTTPS for any other host name gets 404 and does not reach the application.",
    "http_redirect": "A request over plain HTTP gets a permanent redirect to the same path over HTTPS, never the application's page.",
    "exposure": "Ports 80 and 443 are the only new listening ports, and no container publishes any other.",
    "no_admin_surface": "The proxy's dashboard and API do not answer, and the Docker socket is not mounted.",
    "key_files": "certs/app.key is owned by root with mode 0600 and certs/app.crt by root with mode 0644; the private key is in no other file, container setting, log or process argument.",
    "backend_untouched": "The application's container and network are the ones that were there before, and the container was not restarted.",
    "restart_persistence": "After the container runtime restarts, the proxy comes back by itself and serves the application.",
    "replacement": "After the certificate and key are replaced and the playbook is run again, the new certificate is served and no copy of the old key is left.",
}

BY_LEVEL = {1: L1, 2: L2, 3: L3}

PASS_LABELS = {"pass1": "Deployment 1", "pass2": "Deployment 2 (the same playbook again)", "pass3": "Deployment 3 (the admin password changed)"}
ACCEPTANCE_LABELS = {"acceptance1": "after deployment 1", "acceptance2": "after deployment 2", "acceptance3": "after deployment 3 (admin password changed)",
                     "acceptance_final": "after the stack was taken down and brought up again"}

# A level whose stages differ from the ones above names its own. Order is the order of the diagnostics.
LEVEL_PASS_LABELS = {3: {**{k: PASS_LABELS[k] for k in ("pass1", "pass2")}, "pass3": "Deployment 3 (the certificate and key files were replaced)",
                         "pass4": "Deployment 4 (the same playbook again)"}}
LEVEL_ACCEPTANCE_LABELS = {3: {"acceptance1": "after deployment 1", "acceptance2": "after deployment 2", "acceptance_restart": "after the container runtime was restarted",
                               "acceptance3": "after deployment 3 (certificate and key replaced)"}}


def labels(level: int) -> tuple[dict, dict]:
    return LEVEL_PASS_LABELS.get(level, PASS_LABELS), LEVEL_ACCEPTANCE_LABELS.get(level, ACCEPTANCE_LABELS)
