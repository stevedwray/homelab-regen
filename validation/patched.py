#!/usr/bin/env python3
"""Make a labelled working copy of a candidate with one exact-text patch, to find the defects behind the first blocking one.

patched.py SOURCE_TREE DEST_TREE FILE_REL OLD NEW LABEL   (OLD must occur exactly once). The original is never changed;
DEST_TREE gets PATCHES.md appended with the label and the exact change, and the run is recorded under that label.
"""
import shutil
import sys
from pathlib import Path

src, dst, rel, old, new, label = sys.argv[1:7]
if not Path(dst).exists():
    shutil.copytree(src, dst, symlinks=True)
f = Path(dst) / rel
text = f.read_text()
if text.count(old) != 1:
    sys.exit(f"OLD occurs {text.count(old)} times in {rel}")
f.write_text(text.replace(old, new))
with open(Path(dst) / "PATCHES.md", "a") as log:
    log.write(f"## {label}\nfile: {rel}\n- before: `{old}`\n- after:  `{new}`\n\n")
