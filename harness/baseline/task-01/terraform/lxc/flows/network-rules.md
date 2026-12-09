# Network Rules for step-ca-2

## Router Rules

The router gets these rules from `router_rule/4`:

| Source | Destination | Protocol | Port |
|--------|-------------|----------|------|
| workstation | step-ca-2 | tcp | 22 |
| step-ca-2 | router | udp | 53 |
| step-ca-2 | router | tcp | 53 |
| harbor-2 | step-ca-2 | tcp | 443 |
| workstation | step-ca-2 | tcp | 443 |
| step-ca-2 | egress | tcp | 3128 |

## Outbound Rules (allowed_out)

| Source | Destination | Protocol | Port | Trigger | Reason |
|--------|-------------|----------|------|---------|--------|
| step-ca-2 | router | udp | 53 | run | name resolution |
| step-ca-2 | router | tcp | 53 | run | name resolution |
| step-ca-2 | graylog | tcp | 514 | run | logs |
| step-ca-2 | egress | tcp | 3128 | run | allowed internet hosts |

## Proxy Configuration

### Proxy URL
- `http://192.168.30.19:3128`

### No Proxy List
- 127.0.0.1
- localhost
- .lab2.home.arpa
- 192.168.40.18
- 192.168.20.22
- 192.168.10.66
- 192.168.30.19
- 192.168.20.23
- 192.168.40.19
- 192.168.20.21
- 192.168.30.18
- 192.168.20.18
- 192.168.20.19

### Proxy Use
- **apt**: Before the first package task, write `/etc/apt/apt.conf.d/02egress` setting `Acquire::http::Proxy` and `Acquire::https::Proxy` to the proxy (not 01proxy: the base role removes that file)
- **downloads**: Set environment `http_proxy`, `https_proxy` and `no_proxy` on each task that downloads from the internet, and on the entry of each role that does (lxc_tls, harbor_installer); never on the whole play

## Inbound Rules (allowed_in)

| Source | Destination | Protocol | Port | Trigger | Reason |
|--------|-------------|----------|------|---------|--------|
| workstation | step-ca-2 | tcp | 22 | deploy | configuration management |
| openbao-2 | step-ca-2 | tcp | 443 | run | certificate issue and renewal |
| technitium-2 | step-ca-2 | tcp | 443 | run | certificate issue and renewal |
| harbor-2 | step-ca-2 | tcp | 443 | run | certificate issue and renewal |
| authentik-2 | step-ca-2 | tcp | 443 | run | certificate issue and renewal |
| graylog-2 | step-ca-2 | tcp | 443 | run | certificate issue and renewal |
| workstation | step-ca-2 | tcp | 443 | run | health check |
