# Stack Contract: proxy-2

## Purpose
The reverse proxy (Traefik) serves as the main entry point for all web traffic into the lab, providing TLS termination with Let's Encrypt certificates and routing to backend services.

## Network
- Zone: edge_seg
- IP: 192.168.30.18/24
- Gateway: edge zone gateway
- DNS: edge zone gateway

## Inputs
- Cloudflare DNS API token for certificate challenges
- DNS server admin password for publishing records
- Let's Encrypt ACME directory URL and contact email

## Provides
- HTTP (port 80) - redirects to HTTPS
- HTTPS (port 443) - TLS termination with Let's Encrypt certificates
- Routing to backends:
  - Vault (openbao) on port 8200
  - Harbor registry on port 443
  - Authentik on port 443
  - Graylog on port 9000

## Dependencies
- step-ca-2-stack: Root CA certificate must be available
- apt-cacher-2-stack: Package caching for updates
- technitium-2-stack: DNS server for publishing records

## Persistent State
- /opt/proxy-stack/certs: Let's Encrypt certificates and ACME JSON (private keys)
- Docker volumes for container data

## What Must Not Be Edited Casually
- ACME JSON file (contains private keys)
- Traefik configuration files
- Certificate data volume
- DNS API tokens (stored in secrets)

## Operational Notes
- Let's Encrypt has rate limits; use staging directory during development
- Public domain, email, and tokens are never written to the repository
- The container runtime must be configured with outbound proxy settings
- DNS records must be published to the new DNS server for Let's Encrypt challenges
