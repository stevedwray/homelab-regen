"""The new archive is the old one plus one page for each group of paths, and building it twice gives the same bytes."""
import io
import json
import tarfile
import tempfile
import unittest
from pathlib import Path

import yaml

import corpus_api
from test_apidocs import SCHEMA


class Corpus(unittest.TestCase):
    def test_pages_are_added_and_nothing_else_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            old = {"vendor/p/a.md": b"old page\n", "vendor-manifest.json": json.dumps({"vendor/p/a.md": {}}).encode()}
            with tarfile.open(tmp / "old.tar.gz", "w:gz") as tar:
                for name, data in old.items():
                    info = tarfile.TarInfo(name)
                    info.size = len(data)
                    tar.addfile(info, io.BytesIO(data))
            (tmp / "schema.yml").write_text(yaml.safe_dump(SCHEMA))
            for name in ("one", "two"):
                corpus_api.build(tmp / "old.tar.gz", tmp / "schema.yml", "p", "1.0", "https://h/blob/v/s.yml",
                                 tmp / f"{name}.tar.gz")
            self.assertEqual((tmp / "one.tar.gz").read_bytes(), (tmp / "two.tar.gz").read_bytes())
            with tarfile.open(tmp / "one.tar.gz") as tar:
                got = {m.name: tar.extractfile(m).read().decode() for m in tar.getmembers()}
        self.assertEqual(got["vendor/p/a.md"], "old page\n")
        self.assertEqual(sorted(got), ["vendor-manifest.json", "vendor/p/a.md", "vendor/p/api-reference/things-id.md",
                                       "vendor/p/api-reference/things.md"])
        page = got["vendor/p/api-reference/things.md"]
        self.assertIn("## POST /api/v3/things/{id}/start/\n\n    No query parameters", got["vendor/p/api-reference/things-id.md"])
        self.assertIn("## POST /api/v3/things/", page)
        self.assertIn("slug (required): string", page)
        manifest = json.loads(got["vendor-manifest.json"])
        self.assertEqual(sorted(manifest), sorted(n for n in got if n.startswith("vendor/")))


if __name__ == "__main__":
    unittest.main()
