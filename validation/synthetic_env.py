#!/usr/bin/env python3
"""Throwaway credentials and settings for one candidate run, taken from the spec's own variable names.

python3 validation/synthetic_env.py <service> <out folder> [--address 10.0.0.2] [--also NAME | NAME=secretkey ...]

Writes env.sh (export lines, mode 0600) and one file per secret the acceptance tests need. Only the variables the spec
defines are written (secrets, every service's address, gateways, public domain): a candidate that reads any other name fails at that lookup, which is the first blocking defect, and
is recorded as such. A second, lenient pass gives the names it read with `--also`, so that what is wrong after it can
still be seen. Values are random and never reused; nothing here comes from OpenBao or the lab.
"""
import argparse
import secrets
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from speclib import query  # noqa: E402


def build(service: str, out: Path, address: str, also: list[str]) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    asked = list(also)
    secret_names = {k: v for k, v in query("[K, V]", f"secret_variable({service}, K, V)")}
    address_variable = dict(query("[K, V]", f"value({service}, K, V)")).get("address_variable", "")
    values = {name: secrets.token_urlsafe(24) for name in secret_names.values()}
    for spec_alias in [a for a in also if "=" in a]:     # NAME=secretkey: the candidate's own name for a value the spec already defines
        name, key = spec_alias.split("=", 1)
        values[name] = values[secret_names[key]]
    also = [a for a in also if "=" not in a]
    for n in also:       # placeholders that cannot reach anything: addresses in the unrouted validation range, a reserved domain
        if n not in values:
            values[n] = (f"10.99.0.{10 + len(values)}" if n.startswith("LAB_IP_") else
                         "lab.invalid" if "DOMAIN" in n else secrets.token_urlsafe(24))
    if address_variable:
        values[address_variable.upper()] = address
    # the spec also names every other service's address, the gateways and the public domain: a deploy may read them. Placeholders in the
    # unrouted validation range; nothing answers there, which is how a candidate that tries to reach one is seen.
    others = sorted(query("[V]", "value(S, address_variable, V)"))
    for n, (var,) in enumerate(v for v in others if v[0].upper() not in values):
        values[var.upper()] = f"10.99.0.{20 + n}"
    for (var,) in query("[V]", "value(S, gateway_variable, V)"):
        values.setdefault(var.upper(), "10.99.0.1")
    node = dict(query("[K, V]", f"value({service}, K, V)")).get("node")     # the wrapper's own PVE_ENV (spec/wiring.pl, roles.pl lxc_base)
    if node:
        values.setdefault("PVE_ENV", node)
    for (var,) in query("[V]", "value(S, public_domain_variable, V)"):
        values.setdefault(var.upper(), "lab.invalid")
    lines = [f"export {k}='{v}'" for k, v in sorted(values.items())]
    (out / "env.sh").write_text("\n".join(lines) + "\n")
    (out / "env.sh").chmod(0o600)
    for key, name in secret_names.items():
        (out / f"{key}.secret").write_text(values[name])
        (out / f"{key}.secret").chmod(0o600)
    return {"defined_by_spec": sorted(values.keys() - {a.split("=")[0] for a in asked}), "added": sorted(asked), "secrets_written": sorted(secret_names)}


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("service")
    p.add_argument("out", type=Path)
    p.add_argument("--address", default="10.0.0.2")
    p.add_argument("--also", nargs="*", default=[])
    a = p.parse_args()
    summary = build(a.service, a.out, a.address, a.also)
    print(f"{len(summary['defined_by_spec'])} variables from the spec, {len(summary['added'])} added: {a.out}/env.sh")
    return 0


if __name__ == "__main__":
    sys.exit(main())
