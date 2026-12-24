#!/usr/bin/env python3
"""The diagnostics a repair round may show the model, built from a run's recorded evidence.

feedback.py RUN_DIR  ->  text on stdout

Shown: what Ansible reported (exit code, recap, the first failing task and its message, the log around it), which acceptance
requirements failed or were blocked, written as requirements and not as test code, with the recorded evidence values, and
the tail of the container logs. Never shown: the acceptance test source, the patch records, other candidates' results.
Synthetic secret values are already scrubbed from the files by run_candidate.scrub; lines that look like credentials are
dropped again here.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
NOISE = re.compile(r"CryptographyDeprecationWarning|from cryptography\.|^\s*$|^\[WARNING\]: Deprecation|^\s*\^ column")
SECRETISH = re.compile(r"(?i)(bearer\s+\S{8,}|(password|token|secret|key)\s*[=:]\s*\S{8,})")


HIDDEN_EVIDENCE = {"expected", "embedded_password"}

REQUIREMENTS = {   # written for the model: behaviour only, no field names, no test internals, no evaluator version
    "users": "The operator user and the ldapservice user exist and are active.",
    "group": "The group homelab-admins exists and the operator is a member.",
    "provider": "An LDAP provider exists with the base DN the specification gives.",
    "keypair": "The certificate keypair named lab-ldap is the certificate the LDAP provider serves.",
    "bind_flow": "Signing in through the LDAP service runs a flow that asks for the username, checks the password, and logs the user in, in that order.",
    "application": "An application points at the LDAP provider.",
    "role": "A role exists and the ldapservice user holds it.",
    "outpost": "An LDAP outpost serves the provider and reports itself running to the server.",
    "token": "The outpost's own token can be read back from the server.",
    "ldap_operator": "Over LDAP the operator can sign in with the right password, and a wrong password is refused by the server with an invalid-credentials answer (not by a refused connection, a TLS error or a timeout).",
    "ldap_search": "ldapservice can sign in over LDAP and a subtree search returns the operator; the operator's own search does not return ldapservice.",
    "no_extras": "Nothing was created that the task does not ask for.",
}


def requirements(level: int | None = None) -> dict:
    if level:
        from ladder.requirements import BY_LEVEL
        return BY_LEVEL[level]
    return REQUIREMENTS


def clean(text: str, width: int = 500) -> list[str]:
    lines = []
    for raw in ANSI.sub("", text).splitlines():
        if NOISE.search(raw) or SECRETISH.search(raw):
            continue
        lines.append(raw if len(raw) <= width else raw[:width] + " ...")
    return lines


def collapse(lines: list[str], key: int = 60) -> list[str]:
    """Runs of lines that begin alike (a retry loop) become the first line and a count."""
    out, last, n = [], None, 0
    for line in lines:
        k = re.sub(r"\d+", "#", line)[:key]
        if k == last:
            n += 1
            continue
        if n:
            out.append(f"    (the line above repeated {n} more times)")
        out.append(line[:300] + (" ..." if len(line) > 300 else ""))
        last, n = k, 0
    if n:
        out.append(f"    (the line above repeated {n} more times)")
    return out


def around_failure(log: Path, before: int = 6, after: int = 14) -> list[str]:
    lines = clean(log.read_text(errors="replace")) if log.is_file() else []
    for i, line in enumerate(lines):
        if line.startswith("fatal:") or "[ERROR]:" in line:
            return lines[max(0, i - before): i + after]
    return lines[-(before + after):]


def build(run: Path, container_tail: int = 40) -> str:
    result = json.loads((run / "result.json").read_text())
    level = result.get("level")
    reqs = requirements(level)
    if level:
        from ladder.requirements import labels
        PASS_LABELS, ACCEPTANCE_LABELS = labels(level)
    else:
        ACCEPTANCE_LABELS = {k: f"after deployment {k[-1]}" for k in ("acceptance1", "acceptance2")}
        PASS_LABELS = {k: f"Deployment {k[-1]}" for k in ("pass1", "pass2")}
    out = ["# Diagnostics from the last execution", ""]
    for key in PASS_LABELS:
        p = result.get(key)
        if not p:
            continue
        recap = p["recap"][0] if p.get("recap") else {}
        out.append(f"## {PASS_LABELS[key]} — ansible exit code {p['rc']}")
        if recap:
            out.append("recap: " + ", ".join(f"{k}={v}" for k, v in recap.items() if k != "host"))
        if p["rc"] != 0:
            out += ["", "Log around the failure:", "```", *around_failure(run / "logs" / f"{key}.log"), "```"]
        out.append("")
    if result.get("pass1", {}).get("rc") != 0:
        out += ["The second deployment was not run because the first failed. No acceptance tests could be meaningful yet.", ""]
    for key in ACCEPTANCE_LABELS:
        a = result.get(key)
        if not a:
            continue
        failed = {n: r for n, r in a.items() if r["result"] != "pass"}
        out.append(f"## Acceptance requirements {ACCEPTANCE_LABELS[key]}: {len(a) - len(failed)} of {len(a)} met")
        if key == "acceptance1" and result.get("pass1", {}).get("rc") != 0:
            out += ["Not listed one by one: the deployment failed, so the checks could only find the application unfinished.", ""]
            continue
        for n, r in failed.items():
            out.append(f"- {r['result'].upper()} {n}: {reqs.get(n, n)}")
            ev = r["evidence"]
            if isinstance(ev, dict):
                ev = {k: v for k, v in ev.items() if k not in HIDDEN_EVIDENCE}      # what was found, not what the test expects
            out.append(f"    recorded: {json.dumps(ev)[:400]}")
        out.append("")
    if result.get("state_difference"):
        out += ["## The application state changed between the two deployments", json.dumps(result["state_difference"])[:800], ""]
    if result.get("state_difference4"):
        out += ["## The application state changed between deployments 3 and 4", json.dumps(result["state_difference4"])[:800], ""]
    containers = run / "logs" / "containers.log"
    if containers.is_file():
        tail = collapse(clean(containers.read_text(errors="replace")))[-container_tail:]
        if tail:
            out += ["## Container logs (last lines)", "```", *tail, "```", ""]
    return "\n".join(out)


if __name__ == "__main__":
    print(build(Path(sys.argv[1])))
