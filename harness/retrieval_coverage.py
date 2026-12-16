"""Does the documentation library hold what tasks 3, 5, 8 and 13 need? No model; read-only searches.

python3 harness/retrieval_coverage.py <server url> <results.json> [--ca FILE]

The needs are written by hand from each task's spec steps (and are meant to be replaced by derived ones: see checklist.py).
For each: one search limited to the component, 8 results; the rank is the first result whose heading or text matches the
marker, 0 for none. Also prints the component's version in the library next to the version the spec pins.
"""
import json
import re
import sys

import docsproxy
from retrieval_task09 import search

# (task, need, component, query, marker)
NEEDS = [
 (3, "API login", "technitium-dns", "log in to the DNS server API with a user name and password to get a token", r"(?i)/api/user/login|user/login"),
 (3, "API session check", "technitium-dns", "check whether an API session token is valid", r"(?i)session/get"),
 (3, "web service TLS settings", "technitium-dns", "enable HTTPS for the web service with a PKCS#12 certificate", r"webServiceEnableTls|webServiceTlsCertificatePath"),
 (3, "recursion setting", "technitium-dns", "turn recursion off or deny it in the settings", r"(?i)recursion"),
 (3, "create a zone", "technitium-dns", "create a primary zone through the API", r"(?i)zones/create"),
 (3, "add a record", "technitium-dns", "add an A record to a zone through the API", r"(?i)zones/records/add"),
 (3, "container environment", "technitium-dns", "environment variables for the docker container: admin password, domain", r"DNS_SERVER_ADMIN_PASSWORD|DNS_SERVER_DOMAIN"),
 (3, "dns port and https port", "technitium-dns", "ports the server listens on for DNS and the web console over HTTPS", r"53443|5380"),
 (5, "server configuration file", "openbao", "server configuration file: listener with TLS, storage, api address", r"(?i)listener.*tcp|tls_cert_file"),
 (5, "static seal", "openbao", "unseal automatically from a key file on disk (static key seal)", r"(?i)static"),
 (5, "health endpoint", "openbao", "health check endpoint and what status codes mean for an uninitialized or sealed server", r"(?i)sys/health"),
 (5, "audit device to a file", "openbao", "enable a file audit device and where it writes", r"(?i)audit.*file|file.*audit"),
 (5, "approle auth role settings", "openbao", "create an AppRole role with token policies, ttl and secret id ttl", r"(?i)secret_id_ttl|token_policies"),
 (5, "userpass bound cidr", "openbao", "restrict a userpass login to a network CIDR", r"(?i)token_bound_cidrs|bound_cidrs"),
 (5, "raft snapshot", "openbao", "take a snapshot of an integrated storage cluster from the API or CLI", r"(?i)raft/snapshot|operator raft snapshot"),
 (5, "run as a service", "openbao", "systemd unit for the server and the user it runs as", r"(?i)systemd|\[Service\]"),
 (8, "installer configuration file", "harbor", "harbor.yml settings: hostname, https certificate and key, external_url, admin password", r"(?i)external_url|harbor_admin_password"),
 (8, "run prepare and the installer", "harbor", "regenerate the configuration with prepare and restart", r"(?i)prepare"),
 (8, "proxy settings", "harbor", "http proxy settings for the registry and no_proxy", r"(?i)no_proxy"),
 (8, "system configuration API", "harbor", "change system configuration through the API: authentication mode, oidc", r"(?i)configurations|oidc_"),
 (8, "CVE allowlist", "harbor", "system CVE allowlist set through the API", r"(?i)cve_allowlist|allowlist"),
 (8, "scanner settings", "harbor", "vulnerability scanner registration and the endpoint it pulls from", r"(?i)scanner|trivy"),
 (13, "rsyslog file input", "os-and-networking-basics", "rsyslog imfile input to read a log file with a tag", r"(?i)imfile"),
 (13, "rsyslog forward over TCP", "os-and-networking-basics", "forward all messages to a remote server over TCP", r"(?i)omfwd|@@"),
 (13, "rsyslog max message size", "os-and-networking-basics", "set maxMessageSize before inputs load for long lines", r"(?i)maxMessageSize"),
 (13, "Graylog syslog TCP input", "graylog-and-opensearch", "create a syslog TCP input and the port it listens on", r"(?i)syslog.*tcp|tcp.*syslog"),
 (13, "docker syslog log driver", "docker-engine-compose", "send container logs to syslog with the logging driver and its options", r"(?i)syslog-address|log-driver|syslog"),
 (13, "squid access log to syslog", "os-and-networking-basics", "write the proxy's access log to syslog with a facility and tag", r"(?i)squid|access_log"),
]
PINNED = {"technitium-dns": "15.2.0", "openbao": "the version in the step 4 release facts", "harbor": "pinned by the role", "graylog-and-opensearch": "7.2.2"}


def main() -> int:
    ca = sys.argv[sys.argv.index("--ca") + 1] if "--ca" in sys.argv else None
    upstream = docsproxy.Upstream(sys.argv[1], ca)
    rows = []
    for task, need, component, query, marker in NEEDS:
        hits, _ = search(upstream, query, component)
        rank = next((n for n, h in enumerate(hits, 1) if re.search(marker, f"{h.get('heading_path')}\n{h.get('chunk_text')}")), 0)
        rows.append({"task": task, "need": need, "component": component, "query": query, "rank": rank, "results": len(hits),
                     "files": [h["file_path"] for h in hits[:3]]})
        print(f"task {task:2} {need:30} {component:26} rank {rank or '-'} of {len(hits)}")
    for task in sorted({r["task"] for r in rows}):
        sub = [r for r in rows if r["task"] == task]
        print(f"task {task}: {sum(bool(r['rank']) for r in sub)} of {len(sub)} needs found in the top 8")
    json.dump(rows, open(sys.argv[2], "w"), indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
