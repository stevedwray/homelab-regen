#!/usr/bin/env python3
"""Environment accommodations applied by the runner to a COPY of a candidate, never by the model and never saved into the candidate.

The validation guest has no route to a registry (images are preloaded) and the real lab has one. Each accommodation here makes the
guest behave like the lab for something the candidate cannot be blamed for. Every application is recorded (file, line, before,
after) so it is reported apart from the model's repairs. Add a rule only for a limitation of the guest, never to hide a defect.

  pull_always_to_never   docker compose `pull: always` fails in the air-gapped guest; the images are already there
"""
import json
import re
import sys
from pathlib import Path

RULES = [
    ("pull_always_to_never", re.compile(r"^(?P<indent>\s*)pull:\s*(?P<value>always|\"always\"|'always')\s*(?P<comment>#.*)?$"),
     lambda m: f"{m['indent']}pull: never" + (f"  {m['comment']}" if m["comment"] else "")),
]


def apply(tree: Path) -> list[dict]:
    done = []
    for f in sorted(p for p in tree.rglob("*") if p.is_file() and not p.is_symlink() and p.suffix in (".yml", ".yaml", ".j2")):
        lines = f.read_text(errors="replace").splitlines(True)
        changed = False
        for i, line in enumerate(lines):
            for name, pattern, make in RULES:
                m = pattern.match(line.rstrip("\n"))
                if m:
                    new = make(m) + ("\n" if line.endswith("\n") else "")
                    done.append({"rule": name, "file": str(f.relative_to(tree)), "line": i + 1, "before": line.strip(), "after": new.strip()})
                    lines[i], changed = new, True
        if changed:
            f.write_text("".join(lines))
    return done


if __name__ == "__main__":
    print(json.dumps(apply(Path(sys.argv[1])), indent=1))
