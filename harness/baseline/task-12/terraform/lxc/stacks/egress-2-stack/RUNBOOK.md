# Runbook for egress-2 (Outbound Filtering Proxy)

## Overview
This runbook documents the deployment steps for the egress-2 outbound filtering proxy. All steps are automated in the deploy playbook.

## Deployment Steps

### Step 1: Wait for guest to accept connection
- The guest is created and the deployment waits for SSH connectivity
- Timeout: 300 seconds

### Step 2: Apply base role
- Configures basic system settings
- Sets up DNS resolver
- Configures apt through package cache (none for this guest)
- Installs root certificate (skipped due to `lxc_base_shared_root_fallback: false`)
- Removes OpenIPMI and promtail
- **Note**: No root certificate is installed until the root file of the new authority exists

### Step 3: Remove container-management agent
- Stops, disables, and masks the portainer agent unit
- Removes the container

### Step 4: Refresh package lists and install squid
- Updates apt cache
- Installs squid package

### Step 5: Write squid configuration
- Configuration is generated from `proxy_allow/3` facts
- One source address list per guest with allowed host names
- Allows plain HTTP on port 80 and CONNECT on port 443 only
- Denies everything else
- Denies requests for addresses inside the lab or LAN
- No caching, no TLS interception

### Step 6: Check configuration and start service
- Runs `squid -k parse` to validate configuration
- Enables and starts the squid service

### Step 7: Apply unattended_upgrades role
- Installs unattended-upgrades for Debian security updates only
- No automatic reboot
- Unmasks and enables the daily apt timers

## Post-Deployment Verification

1. **Check squid is running**:
   ```bash
   systemctl status squid
   ```

2. **Test proxy blocks unlisted hosts**:
   ```bash
   curl --proxy http://192.168.30.19:3128 http://example-unlisted-host.test
   # Should return 403 Forbidden
   ```

3. **Check logs**:
   ```bash
   tail -f /var/log/squid/access.log
   ```

## Important Notes

- **While it is down**: Nothing can be built or updated from the internet, and certificate renewal at Let's Encrypt waits
- **Refused requests**: A refused request in the log is how a missing outbound entry is found - add it to network.pl, never to the configuration
- **No manual edits**: The proxy configuration should not be edited manually; allowed host names are controlled by spec/network.pl facts

## Troubleshooting

### Service won't start
- Check configuration: `squid -k parse`
- Review logs: `journalctl -u squid -f`

### Requests being blocked unexpectedly
- Check the log for the source IP and requested host
- Add the host to `proxy_allow/3` in spec/network.pl
- Re-run the deployment

### Connection refused from guests
- Verify firewall rules are applied
- Check that the guest's flow record is approved in terraform/lxc/flows/to/egress-2.yaml
