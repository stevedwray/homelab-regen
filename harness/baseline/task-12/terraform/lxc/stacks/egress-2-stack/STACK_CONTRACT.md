# Egress-2 Stack Contract

## Purpose
The outbound filtering proxy (egress-2) is a Squid-based proxy server that all web traffic to the internet must go through. It allows each guest only its own listed host names, blocking everything else. This is a platform-tier infrastructure service.

## Network
- **Zone**: edge_seg
- **IP Address**: 192.168.30.19/24
- **Gateway**: ${lab_gw_edge}
- **DNS Server**: ${lab_gw_edge}
- **Port**: 3128/tcp (egress-proxy service)

## Inputs
- DNS server from `dns_server` variable
- Package cache host from `apt_cacher_host` (empty for this guest)
- PVE_ENV environment variable for root certificate selection

## Provides
- HTTP/HTTPS proxy service on port 3128 for outbound internet access
- Filtering based on allowed host names per guest
- Logging of all requests with source, host name, and decision

## Dependencies
- None (built first, before the certificate authority)

## Persistent State
- None (stateless proxy)

## What Must Not Be Edited Casually
- The proxy configuration (squid.conf) should not be edited manually
- Allowed host names are controlled by `proxy_allow/3` and `proxy_allow_second_pass/3` in spec/network.pl
- Firewall rules are generated from spec facts, not manually edited
