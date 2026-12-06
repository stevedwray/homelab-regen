"""Compare generated output with the spec. Usage: python3 check.py <output-dir>. Reads only; checks stack.yaml (the first slice)."""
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
    return [f"assertz(observed({service}, {k}, {v}))" for k, v in rows]


def mismatches(stack_yaml: Path, service: str = "step_ca") -> str:
    facts = observed(yaml.safe_load(stack_yaml.read_text()) or {}, service) or ["true"]
    goal = (f"consult('{HERE}/spec/load'), {', '.join(facts)}, "
            f"forall(mismatch({service}, K, E, G), (print(mismatch(K, expected(E), got(G))), nl))")
    return subprocess.run(["swipl", "-q", "-g", goal, "-t", "halt"], capture_output=True, text=True, check=True, timeout=60).stdout


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    path = Path(sys.argv[1]) / "terraform/lxc/stacks/step-ca-2-stack/stack.yaml"
    if not path.is_file():
        print(f"missing: {path}")
        return 1
    out = mismatches(path)
    print(out or "stack.yaml matches the spec")
    return 1 if out else 0


if __name__ == "__main__":
    sys.exit(main())
