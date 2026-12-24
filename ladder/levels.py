"""The ladder's levels: one registry for the packet, the static check, the guest run and the feedback."""
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent

# task number -> level. The task number is what harness/repair.py and packet.py take.
LEVELS = {
    31: {"level": 1, "service": "ladder_cache", "doc": "docs/ladder/level-1.md", "ct": 924, "snapshot": "clean-l1", "playbook": "deploy.yml",
         "state_roots": ["/etc/apt-cacher-ng", "/var/cache/apt-cacher-ng"], "stack_dir": None,
         "checklist": "harness/arms/research-l1.md", "acceptance": "ladder.accept_l1"},
    32: {"level": 2, "service": "ladder_data", "doc": "docs/ladder/level-2.md", "ct": 921, "snapshot": "clean-base", "playbook": "deploy.yml",
         "state_roots": ["/opt/authentik-stack"], "stack_dir": "/opt/authentik-stack",
         "checklist": "harness/arms/research-l2.md", "acceptance": "ladder.accept_l2"},
    # ct None: the guest does not exist yet, and run_candidate.py refuses. It is a copy of level 2's with the Traefik image loaded (operator approval).
    33: {"level": 3, "service": "ladder_proxy", "doc": "docs/ladder/level-3.md", "ct": None, "snapshot": "clean-l3", "playbook": "deploy.yml",
         "state_roots": ["/opt/proxy-stack"], "stack_dir": "/opt/proxy-stack",
         "checklist": "harness/arms/research-l3.md", "acceptance": "ladder.accept_l3"},
}

# Stages after deployment 2 whose every test must pass, and repeat deployments beyond the second that must change nothing: (pass, state difference).
EXTRA_STAGES = {1: ["acceptance3"], 2: ["acceptance_final"], 3: ["acceptance_restart", "acceptance3"]}
EXTRA_REPEATS = {3: [("pass4", "state_difference4")]}


def repeats_quiet(result: dict) -> tuple[bool, bool]:
    """(no state change, no change reported) over the level's extra repeat deployments. A level without any is quiet."""
    pairs = EXTRA_REPEATS.get(result.get("level"), [])
    state = all(result.get(d) == {} for _, d in pairs)
    told = all((result.get(p) or {}).get("rc") == 0 and ((result[p].get("recap") or [{}])[0].get("changed")) == 0 for p, _ in pairs)
    return state, told


def by_service(service: str) -> int | None:
    return next((t for t, v in LEVELS.items() if v["service"] == service), None)


def for_task(task) -> dict | None:
    try:
        return LEVELS.get(int(task))
    except (TypeError, ValueError):
        return LEVELS.get(by_service(str(task)))
