"""Add pages made from a product's OpenAPI schema to a copy of the vendor documentation corpus.

python3 corpus_api.py <vendor-corpus.tar.gz> <schema.yml> <component> <version> <source url> <new archive>

The pages hold what `apidocs.py extract` gives, so a builder that searches the library can find the same facts as one
that is handed an extract. Every path of the schema gets a page, one page for each first two path segments. The given
archive is not changed; the new one holds its files, the pages and a manifest listing both.
"""
import gzip
import io
import json
import sys
import tarfile
import textwrap
from pathlib import Path

import apidocs

WIDTH = 160


def pages(schema: dict, component: str, version: str) -> dict[str, str]:
    """{file name: Markdown}. Each operation is a section, so that a search result names it."""
    groups: dict[str, list[str]] = {}
    for path in sorted(schema["paths"]):
        groups.setdefault("/".join(path.strip("/").split("/")[:2]), []).append(path)
    made = {}
    for group, paths in groups.items():
        out = [f"# {component} {version} REST API: /api/v3/{group}/", ""]
        for path in paths:
            lines = apidocs.extract(schema, [path]).splitlines()
            for line, after in zip(lines, lines[1:] + [""]):
                if not line.startswith(" "):
                    out += ["", f"## {line}", ""]
                    if not after.startswith(" "):    # an empty section would not become a chunk, so never be found
                        out.append("    No query parameters and no request body fields.")
                else:                        # long lists of values are wrapped so that a chunk can end between them
                    out += textwrap.wrap(line, WIDTH, initial_indent="", subsequent_indent="        ",
                                         break_long_words=False, break_on_hyphens=False, drop_whitespace=True,
                                         replace_whitespace=False) or [line]
        made[group.replace("/", "-").replace("{", "").replace("}", "") + ".md"] = "\n".join(out).strip() + "\n"
    return made


def build(archive: Path, schema: Path, component: str, version: str, source_url: str, new: Path) -> int:
    if new.exists():
        raise SystemExit(f"{new} exists; give a new name")
    with tarfile.open(archive) as tar:
        files = {m.name: tar.extractfile(m).read() for m in tar.getmembers() if m.isfile()}
    manifest = json.loads(files["vendor-manifest.json"])
    added = pages(apidocs.load(schema), component, version)
    for name, text in added.items():
        where = f"vendor/{component}/api-reference/{name}"
        if where in files:
            raise SystemExit(f"{where} is already in the corpus")
        files[where] = text.encode()
        manifest[where] = {"component": component, "version": version, "ref": f"version/{version}",
                           "source": source_url.split("/blob/")[0], "source_url": source_url, "source_type": "openapi",
                           "origin_path": f"api-reference/{name}", "origin_ext": ".yml"}
    files["vendor-manifest.json"] = json.dumps(manifest, indent=1, sort_keys=True).encode()
    with new.open("wb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as packed:
        with tarfile.open(fileobj=packed, mode="w") as tar:     # the same input gives the same checksum
            for name in sorted(files):
                info = tarfile.TarInfo(name)
                info.size, info.mode = len(files[name]), 0o644
                tar.addfile(info, io.BytesIO(files[name]))
    return len(added)


def main() -> int:
    if len(sys.argv) != 7:
        print(__doc__)
        return 2
    archive, schema, component, version, url, new = sys.argv[1:]
    print(f"added {build(Path(archive), Path(schema), component, version, url, Path(new))} pages: {new}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
