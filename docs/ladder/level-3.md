# Task 33 (ladder level 3): a reverse proxy with TLS

Produce `output/task-33/deploy.yml`, the playbook that puts the reverse proxy Traefik, as a compose stack in `/opt/proxy-stack`, in front of
an application that already runs.

## What is already on the guest

- The container runtime with its compose plugin, and the proxy's image.
- The application: the container `ladder-backend`, answering plain HTTP on port 8080 on the container network `ladder-app` and published nowhere.
- A certificate for the application's host name and its private key, at the paths given in the environment.

## It must

Every numbered step of `ladder_proxy` in the facts, in order, and:

- `https://<host name>/` answers with the application's page, using the supplied certificate;
- a request over HTTPS for any other host name gets 404 and does not reach the application;
- `http://<host name>/<path>` answers with a permanent redirect to `https://<host name>/<path>` and never with the application's page;
- ports 80 and 443 are the only new listening ports, and the proxy's dashboard and API do not answer anywhere;
- the proxy comes back by itself when the container runtime restarts;
- after the certificate and key files are replaced and the playbook is run again, the new certificate is served.

## Out of scope

- Everything in `excludes/2`.
- Any other route, and any change to the application.

## Done when

The playbook passes `ansible-playbook --syntax-check`, every `step/3` is done, a run with unchanged inputs changes nothing and restarts nothing,
and a run after the certificate was replaced serves the new one.
