#!/usr/bin/env python3
"""Chooses the failed drafts for the paired repairs of phase D, by script and with a fixed seed, and prints the plan's `pairs` and `pilot`.

    python3 harness/select_pairs.py ~/homelab-model-tests

The pool: every failed first draft of level 2 and 3 made with the baseline's prompt. The rule was written before the draw: drafts are sorted by
what their first run showed, not by how their earlier repairs went. That outcome is not read here.

  own check    every acceptance test passed after deployment 1, and the playbook then stopped itself
  deployment   the playbook stopped before the service worked
  behaviour    the playbook finished, and a test or the second deployment did not hold
"""
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from paired import tree_sha  # noqa: E402

SEED = 20261229
POOL = [("repair-2026-12-24", "", "rep-L2-", "b12"), ("repair-phase-a-stage1-2026-12-27/results", "", "pa1rep-L2-D-", "a"),
        ("ladder-phase-e-stage1-2026-12-28/ladder-phase-e-stage1/repairs", "", "pe1rep-L2-D-", "e"), ("repair-2026-12-25", "", "rep-L3-", "b3")]
BLOCKS = {1: {"own check": 7, "deployment": 2, "behaviour": 1}, 2: {"own check": 8, "deployment": 2, "behaviour": 0}}       # level 2; level 3: all six in block 1
ON_FRAMEWORK = "~/homelab-model-tests/framework/phase-d-drafts"


def kind(outcome: dict) -> str:
    if outcome["pass1_rc"] == 0:
        return "behaviour"
    return "own check" if len(outcome["passing1"]) == outcome["tests"] else "deployment"


def pool(home: Path) -> list[dict]:
    found = []
    for folder, _, prefix, tag in POOL:
        for first in sorted((home / folder).rglob("round-01/round.json")):
            base = first.parent.parent
            if base.name.startswith(prefix):
                level = 3 if "-L3-" in base.name else 2
                name = f"L{level}-{tag}-{base.name.rsplit('-', 1)[1]}"
                found.append({"name": name, "task": 30 + level, "kind": kind(json.loads(first.read_text())["outcome"]), "candidate": f"{ON_FRAMEWORK}/{name}/tree",
                              "sha256": tree_sha(base / "start"), "source": str(base.relative_to(home))})
    return found


def choose(drafts: list[dict]) -> tuple[list[dict], list[dict]]:
    """(the pairs with their block, the drafts left over), in the order they will run: mixed, so no kind sits at one end."""
    rng, pairs = random.Random(SEED), [{**d, "block": 1} for d in drafts if d["task"] == 33]
    left = []
    for k in ("own check", "deployment", "behaviour"):
        group = sorted((d for d in drafts if d["task"] == 32 and d["kind"] == k), key=lambda d: d["name"])
        rng.shuffle(group)
        for block, wanted in BLOCKS.items():
            pairs += [{**d, "block": block} for d in group[:wanted[k]]]
            group = group[wanted[k]:]
        left += group
    out = []
    for block in BLOCKS:
        part = [p for p in pairs if p["block"] == block]
        rng.shuffle(part)
        out += part
    return out, left


if __name__ == "__main__":
    pairs, left = choose(pool(Path(sys.argv[1]).expanduser()))
    print(json.dumps({"pairs": pairs, "left": left}, indent=1))
