"""Compare spec/roles.pl with the role code in the target repository. Usage: python3 check_roles.py <repo> [git ref, default stable].

For the REVIEWER only: a builder never has the target repository. Reads committed files through git; changes nothing.
Checks names, environment reads, role inclusions, and whether a role changed since its description was last read
(spec/roles_reviewed.pl). It cannot check that a description is complete or correct: that is what re-reading is for.
"""
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROLES = "terraform/lxc/ansible/roles"
ENV = re.compile(r"""lookup\(\s*['"](?:ansible\.builtin\.)?env['"]\s*,\s*['"]([A-Za-z0-9_]+)['"]""")
INCLUDE = re.compile(r"(?:include_role|import_role)\s*:\s*\n\s*name\s*:\s*['\"]?([A-Za-z0-9_]+)")


def facts(goal: str, template: str) -> list[list[str]]:
    query = f"consult('{HERE}/spec/load'), forall({goal}, (writeq_list({template}), nl))"
    helper = "assertz((writeq_list(L) :- atomic_list_concat(L, '\\t', A), write(A)))"
    out = subprocess.run(["swipl", "-q", "-g", f"{helper}, {query}", "-t", "halt"], capture_output=True, text=True, check=True, timeout=60).stdout
    return [line.split("\t") for line in out.splitlines() if line]


def git(repo: str, *args: str) -> str:
    return subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True, check=True, timeout=60).stdout


def read_role(repo: str, ref: str, role: str):
    """(tree id, {path: text}) for one role, or None when the role does not exist at ref."""
    paths = git(repo, "ls-tree", "-r", "--name-only", ref, f"{ROLES}/{role}").split()
    if not paths:
        return None
    tree = git(repo, "rev-parse", f"{ref}:{ROLES}/{role}").strip()
    return tree, {p: git(repo, "show", f"{ref}:{p}") for p in paths}


def code(files: dict) -> str:
    """The role's text without comment lines, so that a name in a comment does not count."""
    return "\n".join(line for text in files.values() for line in text.splitlines() if not line.lstrip().startswith("#"))


def problems(repo: str, ref: str) -> list[str]:
    roles = [r for r, in facts("role(R, _)", "[R]")]
    inputs = facts("role_input(R, N, By, _)", "[R, N, By]")
    reads = facts("role_reads(R, E, _)", "[R, E]")
    defaults = facts("role_default_reads(R, E, V)", "[R, E, V]")
    includes = facts("(includes(R, I, Ws), atomic_list_concat(Ws, ',', W))", "[R, I, W]")
    reviewed = dict(facts("role_reviewed(R, T)", "[R, T]"))
    found = []
    for role, in facts("(distinct(R, uses_role(_, R)), \\+ role(R, _))", "[R]"):
        found.append(f"{role}: used by a service but has no role/2 description")
    for role in roles:
        loaded = read_role(repo, ref, role)
        if loaded is None:
            found.append(f"{role}: not in the target repository at {ref}")
            continue
        tree, files = loaded
        text = code(files)
        env = set(ENV.findall(text))
        for r, name, by in inputs:
            if r == role and (name not in env if by == "environment" else not re.search(rf"\b{re.escape(name)}\b", text)):
                found.append(f"{role}: spec lists input {name} ({by}), the code does not use it")
        recorded = {e for r, e in reads if r == role} | {e for r, e, _ in defaults if r == role}
        recorded |= {n for r, n, by in inputs if r == role and by == "environment"}
        found += [f"{role}: code reads {e} from the environment, the spec does not say so" for e in sorted(env - recorded)]
        found += [f"{role}: spec says it reads {e}, the code does not" for e in sorted(recorded - env)]
        for r, e, var in defaults:
            if r == role and not re.search(rf"^{re.escape(var)}\s*:.*['\"]{re.escape(e)}['\"]", text, re.M):
                found.append(f"{role}: spec says setting {var} avoids reading {e}, the code does not show that")
        in_code = set(INCLUDE.findall(text))
        in_spec = {i: w for r, i, w in includes if r == role}
        found += [f"{role}: code includes {i}, the spec does not say so" for i in sorted(in_code - set(in_spec)) if i != role]
        found += [f"{role}: spec says it includes {i}, the code does not" for i in sorted(set(in_spec) - in_code)]
        for i, switches in in_spec.items():
            found += [f"{role}: switch {s} for {i} is not in the code" for s in switches.split(",") if s and not re.search(rf"\b{s}\b", text)]
        if role not in reviewed:
            found.append(f"{role}: its description has no recorded review (current code {tree})")
        elif reviewed[role] != tree:
            found.append(f"{role}: code changed since the description was read; re-read it, then record {tree}")
    return found


def main() -> int:
    if len(sys.argv) not in (2, 3):
        print(__doc__)
        return 2
    found = problems(sys.argv[1], sys.argv[2] if len(sys.argv) == 3 else "stable")
    print("\n".join(found) if found else "role descriptions agree with the code")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
