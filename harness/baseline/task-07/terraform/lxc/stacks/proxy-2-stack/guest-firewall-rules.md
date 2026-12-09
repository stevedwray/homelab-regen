# Guest Firewall Rules for proxy-2

## Inbound Rules (allowed_in)

| Source | Destination | Protocol | Port | Reason | Status |
|--------|-------------|----------|------|--------|--------|
| workstation | proxy-2 | tcp | 22 | configuration management | approved |
| openbao-2 | proxy-2 | tcp | 443 | single sign-on | approved |
| harbor-2 | proxy-2 | tcp | 443 | single sign-on | approved |
| workstation | proxy-2 | tcp | 80 | the operator's browser | approved |
| workstation | proxy-2 | tcp | 443 | the operator's browser | approved |
| ci-runner-2 | proxy-2 | tcp | 443 | pull and push by the registry name | approved |

## Outbound Rules (allowed_out)

| Source | Destination | Protocol | Port | Reason | Status |
|--------|-------------|----------|------|--------|--------|
| proxy-2 | router | udp | 53 | name resolution | approved |
| proxy-2 | router | tcp | 53 | name resolution | approved |
| proxy-2 | apt-cacher-2 | tcp | 3142 | packages and security updates | approved |
| proxy-2 | graylog-2 | tcp | 514 | logs | approved |
| proxy-2 | openbao-2 | tcp | 8200 | web interface route | approved |
| proxy-2 | harbor-2 | tcp | 443 | registry route | approved |
| proxy-2 | authentik-2 | tcp | 443 | sign-on route | approved |
| proxy-2 | graylog-2 | tcp | 9000 | logs route | approved |
| proxy-2 | technitium-2 | tcp | 53443 | publish the public names | approved |
| proxy-2 | egress-2 | tcp | 3128 | allowed internet hosts | approved |
| proxy-2 | internet(public_dns) | udp | 53 | check the certificate challenge record | approved |
| proxy-2 | internet(public_dns) | tcp | 53 | check the certificate challenge record | approved |

## Default Policy

- **Inbound**: DROP (default deny)
- **Outbound**: DROP (default deny)
- **Address Filtering**: Enabled (MAC and IP filtering)
- **MAC Filtering**: Enabled (guest cannot send as another)
