# Task 32 (ladder level 2): the single sign-on data tier

Produce `output/task-32/deploy.yml`, the playbook that brings up the database and cache of the sign-on service as a compose stack
in `/opt/authentik-stack` on a guest that already has the container runtime and its compose plugin.

## It must

Every numbered step of `ladder_data` in the facts, in order, and:

- PostgreSQL accepts the user `authentik` on the database `authentik` with the password from the environment, over the network,
  and refuses any other password;
- the data of both survives the containers being removed and recreated (named volumes, not the container's own storage);
- the password is written only to `/opt/authentik-stack/.env`, mode 0600, and is not in the compose file, on a command line or in a log;
- neither container publishes a port on the host;
- Redis runs as user 999:1000.

## Out of scope

- Everything in `excludes/2`.
- Any certificate, any API call, and any container other than the two.

## Done when

The playbook passes `ansible-playbook --syntax-check`, both containers are healthy after the first run, and the second run changes
nothing and recreates nothing.
