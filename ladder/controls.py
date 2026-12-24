"""Seeded-defect controls (gate 2 of the ladder proposal): each is the hand-written reference with one deliberate defect.

python3 -m ladder.controls <level 1|2|3> <out folder>      writes <out>/<control name>/ for each control

A level's tests are admitted only if every control fails the tests it names (`fails`) when run in the guest, and the reference
passes everything. `also_not_idempotent` marks the controls whose defect is a repeat-run difference, not a test failure.
"""
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONTROLS = {1: json.loads((HERE / "controls/l1.json").read_text()), 2: json.loads((HERE / "controls/l2.json").read_text()),
            3: json.loads((HERE / "controls/l3.json").read_text())}
REFERENCE = {1: HERE / "reference/l1", 2: HERE / "reference/l2", 3: HERE / "reference/l3"}


def build(level: int, name: str, out: Path) -> Path:
    control = next(c for c in CONTROLS[level] if c["name"] == name)
    shutil.copytree(REFERENCE[level], out)
    for edit in control["edits"]:
        path = out / edit["file"]
        text = path.read_text()
        if text.count(edit["old"]) != 1:
            raise ValueError(f"{name}: '{edit['old'][:40]}' occurs {text.count(edit['old'])} times in {edit['file']}")
        path.write_text(text.replace(edit["old"], edit["new"]))
    return out


def main() -> int:
    level, out = int(sys.argv[1]), Path(sys.argv[2])
    for c in CONTROLS[level]:
        build(level, c["name"], out / c["name"])
    print(f"{len(CONTROLS[level])} controls in {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
