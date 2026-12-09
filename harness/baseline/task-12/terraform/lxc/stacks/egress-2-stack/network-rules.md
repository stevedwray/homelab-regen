# Network Rules for egress-2

## Allowed Outbound Rules

| Source | Destination | Protocol | Port | Status | Reason |
|--------|-------------|----------|------|--------|--------|
| egress-2 | router | UDP | 53 | run | name resolution |
| egress-2 | router | TCP | 53 | run | name resolution |
| egress-2 | graylog-2 | TCP | 514 | run | logs |
| egress-2 | internet(debian) | TCP | 80 | run | on behalf of the guests allowed this set |
| egress-2 | internet(debian) | TCP | 443 | run | on behalf of the guests allowed this set |
| egress-2 | internet(github) | TCP | 80 | run | on behalf of the guests allowed this set |
| egress-2 | internet(github) | TCP | 443 | run | on behalf of the guests allowed this set |
| egress-2 | internet(dockerhub) | TCP | 80 | run | on behalf of the guests allowed this set |
| egress-2 | internet(dockerhub) | TCP | 443 | run | on behalf of the guests allowed this set |
| egress-2 | internet(ghcr) | TCP | 80 | run | on behalf of the guests allowed this set |
| egress-2 | internet(ghcr) | TCP | 443 | run | on behalf of the guests allowed this set |
| egress-2 | internet(letsencrypt) | TCP | 80 | run | on behalf of the guests allowed this set |
| egress-2 | internet(letsencrypt) | TCP | 443 | run | on behalf of the guests allowed this set |
| egress-2 | internet(cloudflare_api) | TCP | 80 | run | on behalf of the guests allowed this set |
| egress-2 | internet(cloudflare_api) | TCP | 443 | run | on behalf of the guests allowed this set |

## Router Rules

| Source | Destination | Protocol | Port |
|--------|-------------|----------|------|
| workstation | egress-2 | TCP | 22 |
| egress-2 | router | UDP | 53 |
| egress-2 | router | TCP | 53 |
| egress-2 | graylog-2 | TCP | 514 |
| workstation | egress-2 | TCP | 3128 |
| apt-cacher-2 | egress-2 | TCP | 3128 |
| authentik-2 | egress-2 | TCP | 3128 |
| graylog-2 | egress-2 | TCP | 3128 |
| harbor-2 | egress-2 | TCP | 3128 |
| openbao-2 | egress-2 | TCP | 3128 |
| step-ca-2 | egress-2 | TCP | 3128 |
| technitium-2 | egress-2 | TCP | 3128 |
| egress-2 | internet(debian) | TCP | 80 |
| egress-2 | internet(debian) | TCP | 443 |
| egress-2 | internet(github) | TCP | 80 |
| egress-2 | internet(github) | TCP | 443 |
| egress-2 | internet(dockerhub) | TCP | 80 |
| egress-2 | internet(dockerhub) | TCP | 443 |
| egress-2 | internet(ghcr) | TCP | 80 |
| egress-2 | internet(ghcr) | TCP | 443 |
| egress-2 | internet(letsencrypt) | TCP | 80 |
| egress-2 | internet(letsencrypt) | TCP | 443 |
| egress-2 | internet(cloudflare_api) | TCP | 80 |
| egress-2 | internet(cloudflare_api) | TCP | 443 |

## Proxy Allow List (First Pass)

| Guest | Source IP | Allowed Host |
|-------|-----------|--------------|
| apt-cacher-2 | 192.168.40.18 | deb.debian.org |
| apt-cacher-2 | 192.168.40.18 | security.debian.org |
| openbao-2 | 192.168.20.21 | deb.debian.org |
| openbao-2 | 192.168.20.21 | security.debian.org |
| step-ca-2 | 192.168.20.18 | deb.debian.org |
| step-ca-2 | 192.168.20.18 | security.debian.org |
| step-ca-2 | 192.168.20.18 | github.com |
| step-ca-2 | 192.168.20.18 | objects.githubusercontent.com |
| step-ca-2 | 192.168.20.18 | release-assets.githubusercontent.com |
| openbao-2 | 192.168.20.21 | github.com |
| openbao-2 | 192.168.20.21 | objects.githubusercontent.com |
| openbao-2 | 192.168.20.21 | release-assets.githubusercontent.com |
| technitium-2 | 192.168.20.19 | github.com |
| technitium-2 | 192.168.20.19 | objects.githubusercontent.com |
| technitium-2 | 192.168.20.19 | release-assets.githubusercontent.com |
| harbor-2 | 192.168.40.19 | github.com |
| harbor-2 | 192.168.40.19 | objects.githubusercontent.com |
| harbor-2 | 192.168.40.19 | release-assets.githubusercontent.com |
| authentik-2 | 192.168.20.22 | github.com |
| authentik-2 | 192.168.20.22 | objects.githubusercontent.com |
| authentik-2 | 192.168.20.22 | release-assets.githubusercontent.com |
| graylog-2 | 192.168.20.23 | github.com |
| graylog-2 | 192.168.20.23 | objects.githubusercontent.com |
| graylog-2 | 192.168.20.23 | release-assets.githubusercontent.com |
| technitium-2 | 192.168.20.19 | hub.docker.com |
| technitium-2 | 192.168.20.19 | registry-1.docker.io |
| technitium-2 | 192.168.20.19 | auth.docker.io |
| technitium-2 | 192.168.20.19 | production.cloudflare.docker.com |
| proxy-2 | 192.168.30.18 | hub.docker.com |
| proxy-2 | 192.168.30.18 | registry-1.docker.io |
| proxy-2 | 192.168.30.18 | auth.docker.io |
| proxy-2 | 192.168.30.18 | production.cloudflare.docker.com |
| authentik-2 | 192.168.20.22 | hub.docker.com |
| authentik-2 | 192.168.20.22 | registry-1.docker.io |
| authentik-2 | 192.168.20.22 | auth.docker.io |
| authentik-2 | 192.168.20.22 | production.cloudflare.docker.com |
| graylog-2 | 192.168.20.23 | hub.docker.com |
| graylog-2 | 192.168.20.23 | registry-1.docker.io |
| graylog-2 | 192.168.20.23 | auth.docker.io |
| graylog-2 | 192.168.20.23 | production.cloudflare.docker.com |
| harbor-2 | 192.168.40.19 | hub.docker.com |
| harbor-2 | 192.168.40.19 | registry-1.docker.io |
| harbor-2 | 192.168.40.19 | auth.docker.io |
| harbor-2 | 192.168.40.19 | production.cloudflare.docker.com |
| authentik-2 | 192.168.20.22 | ghcr.io |
| authentik-2 | 192.168.20.22 | pkg-containers.githubusercontent.com |
| harbor-2 | 192.168.40.19 | ghcr.io |
| harbor-2 | 192.168.40.19 | pkg-containers.githubusercontent.com |
| proxy-2 | 192.168.30.18 | acme-v02.api.letsencrypt.org |
| proxy-2 | 192.168.30.18 | acme-staging-v02.api.letsencrypt.org |
| proxy-2 | 192.168.30.18 | api.cloudflare.com |

## Proxy Allow List (Second Pass)

| Guest | Source IP | Allowed Host |
|-------|-----------|--------------|
| apt-cacher-2 | 192.168.40.18 | deb.debian.org |
| apt-cacher-2 | 192.168.40.18 | security.debian.org |
| openbao-2 | 192.168.20.21 | deb.debian.org |
| openbao-2 | 192.168.20.21 | security.debian.org |
| step-ca-2 | 192.168.20.18 | deb.debian.org |
| step-ca-2 | 192.168.20.18 | security.debian.org |
| harbor-2 | 192.168.40.19 | hub.docker.com |
| harbor-2 | 192.168.40.19 | registry-1.docker.io |
| harbor-2 | 192.168.40.19 | auth.docker.io |
| harbor-2 | 192.168.40.19 | production.cloudflare.docker.com |
| harbor-2 | 192.168.40.19 | ghcr.io |
| harbor-2 | 192.168.40.19 | pkg-containers.githubusercontent.com |
| proxy-2 | 192.168.30.18 | acme-v02.api.letsencrypt.org |
| proxy-2 | 192.168.30.18 | acme-staging-v02.api.letsencrypt.org |
| proxy-2 | 192.168.30.18 | api.cloudflare.com |

## No Proxy List

The following addresses are never sent to the proxy:
- 127.0.0.1
- localhost
- .<public domain>
- 192.168.40.18 (apt-cacher-2)
- 192.168.20.22 (authentik-2)
- 192.168.10.66 (workstation)
- 192.168.30.19 (egress-2 - this proxy)
- 192.168.20.23 (graylog-2)
- 192.168.40.19 (harbor-2)
- 192.168.20.21 (openbao-2)
- 192.168.30.18 (proxy-2)
- 192.168.20.18 (step-ca-2)
- 192.168.20.19 (technitium-2)

## Proxy URL

```
http://192.168.30.19:3128
```
