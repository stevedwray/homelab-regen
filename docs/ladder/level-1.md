# Task 31 (ladder level 1): a package cache as a native systemd service

Produce `output/task-31/deploy.yml`, the playbook that installs and configures the package cache `apt-cacher-ng` on a guest.

## It must

Every numbered step of `ladder_cache` in the facts, in order, and:

- the service answers on port 3142 and its report page `/acng-report.html` is served;
- its maintenance actions need the admin login (`AdminAuth: admin:<password>` in `/etc/apt-cacher-ng/security.conf`); a request without
  the login, or with a wrong one, is refused;
- no HTTPS pass-through: a client cannot tunnel a connection to a host on port 443 through the cache;
- `Proxy:` in `/etc/apt-cacher-ng/acng.conf` points at the outbound proxy;
- the data directory exists and belongs to the service's user and group.

## Out of scope

- Everything in `excludes/2`.
- The lab's carried roles (base role, unattended upgrades and the others): this task is the cache and nothing else.
- Any change to the guest's own apt configuration.

## Done when

The playbook passes `ansible-playbook --syntax-check`, every `step/3` is done, the second run changes nothing, and changing the admin
password and running again changes the configuration and restarts the service once.
