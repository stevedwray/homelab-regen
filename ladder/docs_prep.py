#!/usr/bin/env python3
"""Prepare documentation additions for the library, in the offline-library's own format. Reads the fetched pages in RAW and writes OUT
(vendor/<component>/<NN-source>/....md plus vendor-manifest-additions.json and SOURCES.md). It changes no live service: loading OUT into the
documentation service is a separate step that needs the operator's approval.

python3 ladder/docs_prep.py RAW OUT
"""
import hashlib
import html
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

DATE = "2026-12-18"
ANSIBLE_MARK = re.compile(r"\b([OVCIBRMEPULS])\(([^)]*)\)")


def md_text(value) -> str:
    if isinstance(value, list):
        return "\n\n".join(md_text(v) for v in value)
    text = str(value or "")
    return ANSIBLE_MARK.sub(lambda m: f"`{m.group(2).split('|')[0]}`" if m.group(1) in "OVCI" else m.group(2).split("|")[0], text)


def sample_text(value) -> str:
    """A sample on one line: text as it is, anything else (and text of several lines) as JSON."""
    text = value if isinstance(value, str) and value and "\n" not in value else json.dumps(value, ensure_ascii=False)
    return f"`` {text} ``" if "`" in text else f"`{text}`"


def return_values(fields: dict, depth: int = 0) -> list[str]:
    """One line for each returned field, nested fields indented below their parent. Until 28 December 2026 only the first level was written, without samples."""
    out = []
    for name, v in sorted(fields.items()):
        kind = v.get("type", "") + (f" of {v['elements']}" if v.get("elements") else "")
        returned = f"returned {md_text(v['returned'])}" if v.get("returned") else "" if depth else "returned "
        text = md_text(v.get("description"))
        text = re.sub(r"\s*\n\s*", " ", text) if depth else text
        bits = [text if not text or text.rstrip()[-1] in ".:!?" or not ({"choices", "sample", "contains"} & v.keys()) else text.rstrip() + "."]
        if v.get("choices"):
            bits.append("One of " + ", ".join(f"`{c}`" for c in v["choices"]) + ".")
        if "sample" in v:
            bits.append(f"Sample: {sample_text(v['sample'])}")
        if v.get("contains"):
            bits.append("Each item has these fields:" if v.get("type") == "list" else "Fields:")
        out.append(f"{'  ' * depth}- `{name}` ({'; '.join(b for b in (kind, returned) if b)}): " + " ".join(bits))
        out += return_values(v.get("contains") or {}, depth + 1)
    return out


def module_page(fqcn: str, doc: dict, source: str) -> str:
    d = doc["doc"]
    out = [f"# {fqcn}", "", f"{md_text(d.get('short_description'))}", "",
           f"Collection: {d.get('collection', '')}. Version added: {d.get('version_added', 'n/a')}. Source: {source}.", "", "## Description", "", md_text(d.get("description")), "",
           "## Parameters", ""]
    for name, o in sorted((d.get("options") or {}).items()):
        bits = [f"type {o.get('type', 'str')}"]
        if o.get("required"):
            bits.append("required")
        if "default" in o:
            bits.append(f"default `{o['default']}`")
        if o.get("choices"):
            bits.append("choices " + ", ".join(f"`{c}`" for c in (o["choices"] if isinstance(o["choices"], list) else o["choices"])))
        if o.get("aliases"):
            bits.append("aliases " + ", ".join(o["aliases"]))
        out += [f"### `{name}`", "", f"({'; '.join(bits)})", "", md_text(o.get("description")), ""]
        for sub, so in sorted((o.get("suboptions") or {}).items()):
            out += [f"- `{name}.{sub}` (type {so.get('type', 'str')}): {md_text(so.get('description'))}"]
        out.append("")
    if d.get("notes"):
        out += ["## Notes", "", *[f"- {md_text(n)}" for n in d["notes"]], ""]
    if doc.get("examples"):
        out += ["## Examples", "", "```yaml", doc["examples"].strip(), "```", ""]
    if doc.get("return"):
        out += ["## Return values", "", *return_values(doc["return"]), ""]
    return "\n".join(out)


class Plain(HTMLParser):
    SKIP = {"script", "style", "head", "nav"}

    def __init__(self):
        super().__init__()
        self.out, self.skip, self.pre, self.href = [], 0, False, None

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip += 1
        elif tag in ("h1", "h2", "h3", "h4", "h5"):
            self.out.append("\n\n" + "#" * int(tag[1]) + " ")
        elif tag == "pre":
            self.pre = True
            self.out.append("\n\n```\n")
        elif tag in ("p", "div", "br", "tr", "dt", "dd"):
            self.out.append("\n")
        elif tag == "li":
            self.out.append("\n- ")
        elif tag in ("td", "th"):
            self.out.append(" | ")
        elif tag in ("code", "tt", "kbd") and not self.pre:
            self.out.append("`")

    def handle_endtag(self, tag):
        if tag in self.SKIP:
            self.skip -= 1
        elif tag == "pre":
            self.pre = False
            self.out.append("\n```\n")
        elif tag in ("code", "tt", "kbd") and not self.pre:
            self.out.append("`")
        elif tag in ("h1", "h2", "h3", "h4", "h5", "p"):
            self.out.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.out.append(data if self.pre else re.sub(r"\s+", " ", data))


def html_to_md(raw: str, strip: tuple = ()) -> str:
    p = Plain()
    p.feed(raw)
    text = html.unescape("".join(p.out))
    for s in strip:
        text = text.replace(s, "")
    text = re.sub(r"[ \t]+\n", "\n", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip() + "\n"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def main() -> int:
    raw, out = Path(sys.argv[1]), Path(sys.argv[2])
    manifest, sources = {}, []

    def put(rel: str, text: str, component: str, version: str, source: str, url: str, origin: Path | None):
        path = out / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        manifest[rel] = {"component": component, "version": version, "source": source, "source_type": "ladder-additions", "ref": None,
                         "origin_path": origin.name if origin else source, "origin_ext": origin.suffix if origin else ".json", "source_url": url}
        sources.append(f"| `{rel}` | {component} | {version} | {url} | {DATE} | {sha(origin) if origin else '(generated from ansible-doc on the validation guest)'} |")

    docs = json.loads((raw / "ansible-doc-guest.json").read_text())
    for fqcn, doc in sorted(docs.items()):
        component = "ansible-community-docker" if fqcn.startswith("community.docker.") else "ansible-core"
        version = "5.0.4 (the collection on the validation guest)" if component == "ansible-community-docker" else "2.22.1"
        put(f"vendor/{component}/90-ansible-doc-cli/modules/{fqcn}.md", module_page(fqcn, doc, "ansible-doc -j on the validation guest"),
            component, version, "ansible-doc -j -t module", "ansible-doc on the validation guest", None)

    acng_version = "3.7.5-1 (Debian 13 trixie)"
    base = "https://www.unix-ag.uni-kl.de/~bloch/acng/html/"
    for page, title in (("Intro", "introduction"), ("config-servquick", "basic server configuration"), ("config-serv", "advanced server configuration"),
                        ("secure", "security and access control"), ("maint", "maintenance and cleanup"), ("howtos", "howtos")):
        f = raw / f"acng-{page}.html"
        body = html_to_md(f.read_text(errors="replace"), strip=("Previous | Contents | Next",))
        put(f"vendor/apt-cacher-ng/00-upstream-manual/{page}.md", f"# Apt-Cacher NG user manual: {title}\n\n{body}", "apt-cacher-ng", acng_version,
            "Apt-Cacher NG user manual", base + page + ".html", f)
    f = raw / "acng-man8.html"
    put("vendor/apt-cacher-ng/01-debian-manpage/apt-cacher-ng.8.md", "# apt-cacher-ng(8): Debian 13 manual page\n\n" + html_to_md(f.read_text(errors="replace")), "apt-cacher-ng",
        acng_version, "Debian manual page", "https://manpages.debian.org/trixie/apt-cacher-ng/apt-cacher-ng.8.en.html", f)
    f = raw / "acng.conf.sample"
    put("vendor/apt-cacher-ng/02-packaged-config/acng.conf.md",
        "# acng.conf: the packaged configuration file of apt-cacher-ng 3.7.5-1\n\nEvery setting of `/etc/apt-cacher-ng/acng.conf` with the comment upstream gives it. "
        "Settings such as `CacheDir`, `Proxy`, `PassThroughPattern`, `Port` and `BindAddress` are set here; `AdminAuth` belongs in `/etc/apt-cacher-ng/security.conf`. "
        "Other files in the directory can override this one.\n\n```\n" + f.read_text() + "\n```\n", "apt-cacher-ng", acng_version, "Debian packaging, conf/acng.conf.in",
        "https://salsa.debian.org/blade/apt-cacher-ng/-/blob/debian/3.7.5-1/conf/acng.conf.in", f)

    f = raw / "postgres-image-README.md"
    put("vendor/datastores/90-docker-library/postgres-image.md", "# PostgreSQL official Docker image (postgres:16-alpine is PostgreSQL 16.16)\n\n" + f.read_text(), "datastores",
        "Postgres 16 image (16.16 on the validation guest)", "docker-library/docs postgres README", "https://github.com/docker-library/docs/blob/master/postgres/README.md", f)
    f = raw / "redis-image-README.md"
    put("vendor/datastores/90-docker-library/redis-image.md", "# Redis official Docker image (redis:alpine is Redis 8.12.2 on the validation guest)\n\n" + f.read_text(), "datastores",
        "Redis alpine image (8.12.2 on the validation guest)", "docker-library/docs redis README", "https://github.com/docker-library/docs/blob/master/redis/README.md", f)
    f = raw / "pg_isready16.html"
    put("vendor/datastores/91-postgresql-16-html/app-pg-isready.md", "# pg_isready (PostgreSQL 16)\n\n" + html_to_md(f.read_text(errors="replace")), "datastores",
        "Postgres 16", "PostgreSQL 16 documentation", "https://www.postgresql.org/docs/16/app-pg-isready.html", f)

    (out / "vendor-manifest-additions.json").write_text(json.dumps(manifest, indent=1, sort_keys=True))
    (out / "SOURCES.md").write_text("# Documentation additions: sources\n\n| file | component | version | upstream | fetched | sha256 (first 16) |\n|---|---|---|---|---|---|\n" + "\n".join(sources) + "\n")
    print(f"{len(manifest)} pages in {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
