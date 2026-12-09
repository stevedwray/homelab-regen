# Runbook for proxy-2

## Pre-deployment steps

1. **Create Cloudflare token**
   - Create a Cloudflare API token with permissions limited to editing DNS records in the `lab2.home.arpa` zone only
   - Add the token to the bootstrap note and the secret store as `CF_DNS_API_TOKEN_2`

2. **Configure router**
   - On the router, forward queries for `lab2.home.arpa` to the new DNS server (192.168.20.19)
   - This is a router change requiring operator approval
   - Until this is done, no guest or browser can resolve the names

3. **Set up secrets**
   - Ensure `CF_DNS_API_TOKEN_2` exists in the secret store
   - Ensure `TECHNITIUM_2_ADMIN_PASSWORD` exists in the secret store
   - Ensure `LAB_PUBLIC_DOMAIN_2` is set
   - Ensure `LAB_ACME_DIRECTORY_2` is set (use staging directory during development)
   - Ensure `LAB_ACME_EMAIL_2` is set

## Deployment steps

1. Run the deployment playbook:
   ```bash
   ansible-playbook terraform/lxc/ansible/playbooks/deploy-proxy-2.yml
   ```

2. Verify Traefik is running:
   ```bash
   docker ps | grep traefik
   ```

3. Check logs for any errors:
   ```bash
   docker logs traefik
   ```

4. Verify DNS records were published:
   ```bash
   dig @192.168.20.19 vault.lab2.home.arpa
   dig @192.168.20.19 registry.lab2.home.arpa
   dig @192.168.20.19 auth.lab2.home.arpa
   dig @192.168.20.19 logs.lab2.home.arpa
   ```

## Post-deployment steps

1. Test the smoke test:
   ```bash
   ./terraform/lxc/stacks/proxy-2-stack/smoke-test.sh
   ```

2. Verify Let's Encrypt certificates are being issued:
   - Check `/opt/proxy-stack/certs/letsencrypt/acme.json` for certificate data
   - Monitor Traefik logs for certificate acquisition

3. Test routing:
   ```bash
   curl https://vault.lab2.home.arpa/v1/sys/health --resolve vault.lab2.home.arpa:192.168.30.18
   ```

## Troubleshooting

1. **Certificate issues**
   - Check if staging directory is being used during development
   - Verify Cloudflare token has correct permissions
   - Check DNS propagation with `dig`

2. **DNS record issues**
   - Verify TECHNITIUM_2_ADMIN_PASSWORD is correct
   - Check Technitium API is accessible from the proxy
   - Review Technitium logs

3. **Network issues**
   - Verify outbound proxy settings are correct
   - Check firewall rules allow required connections
   - Verify DNS resolution works

## Maintenance

1. **Certificate renewal**
   - Traefik handles automatic renewal
   - Monitor for renewal failures in logs

2. **Log rotation**
   - Traefik logs are managed by Docker's json-file driver
   - Configure Docker log rotation if needed

3. **Security updates**
   - Unattended upgrades are enabled
   - Monitor for failed updates
