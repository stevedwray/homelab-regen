"""Compare generated output with the spec. Usage: python3 check.py <output-dir> [service, default step_ca]. Reads only.

Checks stack.yaml, and that no file (documents aside) names a service of the existing lab."""
import re
import subprocess
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent


def atom(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    return "'" + str(v).replace("\\", "\\\\").replace("'", "\\'") + "'"


def observed(doc: dict, service: str) -> list[str]:
    rows = [(k, atom(v)) for k, v in doc.items() if isinstance(v, (str, int, bool))]
    if (doc.get("network") or {}).get("zone"):
        rows.append(("zone", atom(doc["network"]["zone"])))
    for p in doc.get("provides") or []:
        rows.append(("provides", f"{atom(p.get('service'))}-{atom(p.get('port'))}-{atom(p.get('protocol'))}"))
    rows += [("depends_on", atom(d)) for d in doc.get("depends_on") or []]
    mount = doc.get("extra_mount") or {}
    if mount:
        rows.append(("data_volume", f"{atom(mount.get('path'))}-{atom(mount.get('size'))}-{atom(mount.get('backup_policy'))}"))
    docker = doc.get("docker_mount") or {}
    if docker:
        rows.append(("docker_volume", f"{atom(docker.get('size'))}-{atom(docker.get('backup_policy'))}"))
    return [f"assertz(observed({service}, {k}, {v}))" for k, v in rows]


def mismatches(stack_yaml: Path, service: str = "step_ca") -> str:
    facts = observed(yaml.safe_load(stack_yaml.read_text()) or {}, service) or ["true"]
    goal = (f"consult('{HERE}/spec/load'), {', '.join(facts)}, "
            f"forall(mismatch({service}, K, E, G), (print(mismatch(K, expected(E), got(G))), nl))")
    return subprocess.run(["swipl", "-q", "-g", goal, "-t", "halt"], capture_output=True, text=True, check=True, timeout=60).stdout


def borrowed(output: Path) -> str:
    names = subprocess.run([str(HERE / "ask.sh"), "existing_lab(N)"], capture_output=True, text=True, check=True, timeout=60).stdout
    pattern = re.compile(r"\b(" + "|".join(re.findall(r"existing_lab\((\w+)\)", names)) + r")\b", re.IGNORECASE)
    found = [f"borrowed from the existing lab: {f.relative_to(output)}: {m}"
             for f in sorted(output.rglob("*")) if f.is_file() and f.suffix != ".md"
             for m in sorted(set(pattern.findall(f.read_text(errors="replace"))))]
    return "".join(line + "\n" for line in found)


def main() -> int:
    if len(sys.argv) not in (2, 3):
        print(__doc__)
        return 2
    service = sys.argv[2] if len(sys.argv) == 3 else "step_ca"
    stack = subprocess.run([str(HERE / "ask.sh"), f"value({service}, stack, S)"], capture_output=True, text=True, check=True, timeout=60).stdout
    if "'" not in stack:
        print(f"no stack recorded for service {service}")
        return 2
    path = Path(sys.argv[1]) / "terraform/lxc/stacks" / stack.split("'")[1] / "stack.yaml"
    if not path.is_file():
        print(f"missing: {path}")
        return 1
    out = mismatches(path, service) + borrowed(Path(sys.argv[1]))
    print(out or "stack.yaml matches the spec and no existing-lab names found; playbook, scripts and tests are NOT checked")
    return 1 if out else 0


if __name__ == "__main__":
    sys.exit(main())
