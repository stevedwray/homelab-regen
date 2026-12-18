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
}


def by_service(service: str) -> int | None:
    return next((t for t, v in LEVELS.items() if v["service"] == service), None)


def for_task(task) -> dict | None:
    try:
        return LEVELS.get(int(task))
    except (TypeError, ValueError):
        return LEVELS.get(by_service(str(task)))
