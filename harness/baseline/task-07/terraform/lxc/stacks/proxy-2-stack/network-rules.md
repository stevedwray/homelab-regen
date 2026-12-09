# Network Rules for proxy-2

## Router Rules

| Source | Destination | Protocol | Port | Reason |
|--------|-------------|----------|------|--------|
| workstation | proxy-2 | tcp | 22 | configuration management |
| proxy-2 | router | udp | 53 | name resolution |
| proxy-2 | router | tcp | 53 | name resolution |
| proxy-2 | apt-cacher-2 | tcp | 3142 | packages and security updates |
| proxy-2 | graylog-2 | tcp | 514 | logs |
| openbao-2 | proxy-2 | tcp | 443 | single sign-on |
| harbor-2 | proxy-2 | tcp | 443 | single sign-on |
| workstation | proxy-2 | tcp | 80 | the operator's browser |
| workstation | proxy-2 | tcp | 443 | the operator's browser |
| proxy-2 | openbao-2 | tcp | 8200 | web interface route |
| proxy-2 | harbor-2 | tcp | 443 | registry route |
| proxy-2 | authentik-2 | tcp | 443 | sign-on route |
| proxy-2 | graylog-2 | tcp | 9000 | logs route |
| proxy-2 | technitium-2 | tcp | 53443 | publish the public names |
| ci-runner-2 | proxy-2 | tcp | 443 | pull and push by the registry name |
| proxy-2 | internet(public_dns) | udp | 53 | check the certificate challenge record |
| proxy-2 | internet(public_dns) | tcp | 53 | check the certificate challenge record |

## Outbound Proxy Configuration

- **Proxy URL**: http://192.168.30.19:3128
- **No Proxy**: 127.0.0.1, localhost, .lab2.home.arpa, 192.168.40.18, 192.168.20.22, 192.168.10.66, 192.168.30.19, 192.168.20.23, 192.168.40.19, 192.168.20.21, 192.168.30.18, 192.168.20.18, 192.168.20.19

## Proxy Use Configuration

- **Container Runtime**: docker_base_daemon_extra with proxies configuration
- **Application**: HTTPS_PROXY and NO_PROXY environment variables in docker-compose.yml
