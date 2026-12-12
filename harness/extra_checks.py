"""Checks the harness runs beside check.py. Their findings are recorded, never given to the builder.

- misplaced: task keywords written as module arguments (ansible_scan.py)
- invented_env: environment variables the output reads that the packet never names
- syntax: `ansible-playbook --syntax-check` through check.py's own guarded function; needs a target repository
"""
import functools
import re
from pathlib import Path

import ansible_scan
from check import code_files, column, syntax_check, text

ENV_READ = re.compile(r"""lookup\(\s*['"](?:ansible\.builtin\.)?env['"]\s*,\s*['"](\w+)['"]|ansible_env(?:\.|\[['"])(\w+)""")
STANDARD = {"HOME", "PATH", "USER"}


@functools.cache
def spec_variables() -> frozenset:
    """Address and gateway variables of every guest: a packet names only its own, but .env.<node> holds them all."""
    names = set()
    for key in ("address_variable", "gateway_variable"):
        names |= {v.upper() for v in column("V", f"value(_, {key}, V)")}
    return frozenset(names | {f"TF_VAR_{n.lower()}" for n in names})


def invented_env(output: Path, packet: str) -> list[str]:
    """A name neither the packet nor the spec has was made up, so nothing will set it and the lookup returns ''."""
    found = {}
    for path in code_files(output):
        for match in ENV_READ.finditer(text(path)):
            name = match.group(1) or match.group(2)
            if name not in STANDARD | spec_variables() and not re.search(rf"\b{name}\b", packet, re.IGNORECASE):
                found.setdefault(name, str(path.relative_to(output)))
    return [f"reads {name}, which the packet never names ({where})" for name, where in sorted(found.items())]


def syntax(output: Path, target: Path | None) -> list[str] | None:
    """None when it could not be run (no target repository, no ansible-playbook, or no playbook in the output)."""
    playbooks = sorted((output / "terraform/lxc/ansible/playbooks").glob("*.yml"))
    if not playbooks or target is None:
        return None
    findings: list[str] = []
    for playbook in playbooks:
        notes: list[str] = []
        result = syntax_check(output, playbook, target, notes)
        if notes:
            return None
        findings += [f"{playbook.name}: {line}" for line in result]
    return findings


def run_all(output: Path, packet: str, target: Path | None) -> dict:
    return {"misplaced": ansible_scan.scan(output), "invented_env": invented_env(output, packet),
            "syntax": syntax(output, target)}
