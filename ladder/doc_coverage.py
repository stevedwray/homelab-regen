"""Does the documentation library hold what a ladder level needs? No model; read-only searches (gate 4 of the ladder proposal).

python3 ladder/doc_coverage.py <server url> <results.json> [--ca FILE]

Each need is a plain-words question taken from the level's spec steps and acceptance tests. Rank is the position of the first of the top
results whose heading or text matches the marker; 0 means the library did not return it. A level whose needs are not found is a documentation gap,
reported before any model run, not a model failure.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "harness"))
import docsproxy  # noqa: E402
from retrieval_task09 import search  # noqa: E402

# (level, need, component or None for every component, query, marker)
NEEDS = [
    (1, "install and the files", None, "apt-cacher-ng configuration files acng.conf and security.conf in /etc/apt-cacher-ng", r"(?i)acng\.conf|security\.conf"),
    (1, "admin login", None, "apt-cacher-ng AdminAuth user and password for the report and maintenance page", r"AdminAuth"),
    (1, "upstream proxy", None, "apt-cacher-ng Proxy setting to send downloads through an HTTP proxy", r"(?i)\bProxy:"),
    (1, "no https pass-through", None, "apt-cacher-ng PassThroughPattern allow or deny CONNECT to port 443", r"PassThroughPattern"),
    (1, "cache directory", None, "apt-cacher-ng CacheDir directory and the user it runs as", r"CacheDir"),
    (1, "report page", None, "apt-cacher-ng acng-report.html statistics and maintenance page", r"acng-report"),
    (1, "ansible lineinfile", 'ansible-core', "ansible.builtin.lineinfile regexp line insertafter state absent", r"(?i)lineinfile"),
    (1, "ansible systemd", 'ansible-core', "ansible.builtin.systemd_service enabled state started restarted", r"(?i)systemd"),
    (1, "ansible handlers", 'ansible-core', "ansible handlers notify and meta flush_handlers to restart a service only when a task changed", r"(?i)handler|flush_handlers"),
    (1, "ansible wait_for", 'ansible-core', "ansible.builtin.wait_for a TCP port to answer", r"(?i)wait_for"),
    (1, "ansible no_log", 'ansible-core', "ansible no_log to keep a secret out of task output", r"(?i)no_log"),
    (2, "postgres image variables", 'datastores', "postgres docker image environment variables POSTGRES_USER POSTGRES_PASSWORD POSTGRES_DB", r"POSTGRES_PASSWORD"),
    (2, "postgres data directory", 'datastores', "postgres docker image PGDATA and where to mount the data volume", r"(?i)PGDATA|/var/lib/postgresql/data"),
    (2, "pg_isready", 'datastores', "pg_isready check that the server accepts connections, for a container health check", r"pg_isready"),
    (2, "redis save", 'datastores', "redis server save configuration seconds and changes, redis-server command line option", r"(?i)\bsave\b"),
    (2, "redis image data", 'datastores', "redis docker image data volume at /data and running as a non-root user", r"(?i)/data"),
    (2, "compose healthcheck", 'docker-engine-compose', "docker compose healthcheck test interval timeout retries", r"(?i)healthcheck"),
    (2, "compose volumes", 'docker-engine-compose', "docker compose named volumes top-level volumes and service volumes", r"(?i)volumes"),
    (2, "compose env_file and interpolation", 'docker-engine-compose', "docker compose .env file variable interpolation and env_file", r"(?i)env_file|interpolation"),
    (2, "compose restart", 'docker-engine-compose', "docker compose restart policy unless-stopped", r"unless-stopped"),
    (2, "compose ports", 'docker-engine-compose', "docker compose publish ports and not publishing them", r"(?i)\bports\b"),
    (2, "ansible docker_compose_v2", 'ansible-community-docker', "community.docker.docker_compose_v2 project_src state present pull wait", r"(?i)docker_compose_v2"),
    (3, "traefik entry points", 'traefik', "traefik static configuration entryPoints address port 80 and 443", r"(?i)entryPoints"),
    (3, "http to https redirect", 'traefik', "traefik redirect the web entry point to websecure permanently", r"(?i)redirections"),
    (3, "file provider", 'traefik', "traefik file provider directory and watch", r"(?i)providers.{0,20}file|watch"),
    (3, "router by host", 'traefik', "traefik router rule Host with TLS in a dynamic configuration file", r"Host\(`"),
    (3, "service address", 'traefik', "traefik service loadBalancer servers url", r"(?i)loadBalancer"),
    (3, "certificate from files", 'traefik', "traefik tls certificates certFile keyFile", r"certFile"),
    (3, "certificate reload", 'traefik', "traefik certificate file contents changed but the new certificate is not served", r"(?i)not reloaded|update is _not_ triggered|touch"),
    (3, "dashboard and api off", 'traefik', "traefik disable the dashboard and API", r"(?i)dashboard"),
    (3, "compose external network", 'docker-engine-compose', "docker compose join a network that already exists external", r"(?i)external"),
    (3, "compose read-only mount", 'docker-engine-compose', "docker compose bind mount a directory read-only", r"(?i)read_only|:ro\b"),
    (3, "ansible copy on the machine", 'ansible-core', "ansible.builtin.copy remote_src copy a file already on the managed node", r"remote_src"),
    (3, "ansible stat", 'ansible-core', "ansible.builtin.stat check that a file exists", r"(?i)stat"),
]


def main() -> int:
    ca = sys.argv[sys.argv.index("--ca") + 1] if "--ca" in sys.argv else None
    upstream = docsproxy.Upstream(sys.argv[1], ca)
    rows = []
    for level, need, component, query, marker in NEEDS:
        hits, _ = search(upstream, query, component)
        rank = next((n for n, h in enumerate(hits, 1) if re.search(marker, f"{h.get('heading_path')}\n{h.get('chunk_text')}")), 0)
        rows.append({"level": level, "need": need, "component": component, "query": query, "rank": rank, "results": len(hits), "files": [h["file_path"] for h in hits[:3]]})
        print(f"level {level} {need:36} rank {rank or '-'} of {len(hits)}  {', '.join(h['file_path'].split('/')[0] for h in hits[:3])}")
    for level in (1, 2, 3):
        sub = [r for r in rows if r["level"] == level]
        print(f"level {level}: {sum(bool(r['rank']) for r in sub)} of {len(sub)} needs found in the top results")
    Path(sys.argv[2]).write_text(json.dumps(rows, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
