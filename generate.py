"""Write, from the spec alone and with no model, the files that need no judgement. A feasibility prototype.

python3 generate.py <task> --out <new folder>

Written: what is a direct rendering of facts (guest definition, node binding, inventory and flow records, network
tables, env additions, additions to existing files, policies, literal configuration). NOT written: anything the spec
states only as prose (step/3, auth_role/4 settings, smoke_test/2, operator_step/2). NOT-GENERATED.md lists those.
Nothing is applied or run.
"""
import argparse
import json
import re
from pathlib import Path

import yaml

from speclib import TASKS, column, one, query

NODE = "pve-lab"


def values(service: str) -> dict:
    return {k: v for k, v in query("[K, V]", f"value({service}, K, V)")}


def stack_yaml(service: str, v: dict) -> str:
    size = dict(query("[K, V]", f"size({service}, K, V)"))
    prop = dict(query("[K, V]", f"property({service}, K, V)"))
    gateway = "${%s}" % v["gateway_variable"]
    doc = {"hostname": v["hostname"], "ip_address": "${%s}/24" % v["address_variable"], "gateway": gateway,
           "dns_server": gateway, "vmid": v["vmid"]}
    doc |= {k: size[k] for k in ("cores", "memory", "swap", "rootfs_size") if k in size}
    doc |= {"storage_profile": prop.get("storage_profile", "platform-default"), "template_name": v["template_name"],
            "tags": column("T", f"tag({service}, T)"),
            "depends_on": column("N", f"(depends_on({service}, P), stack_name(P, N) ; depends_on_stack({service}, N))"),
            "provides": [{"service": n, "port": p, "protocol": pr}
                         for n, p, pr in query("[N, P, Pr]", f"provides({service}, N, P, Pr)")],
            "network": {"zone": one("Z", f"zone({service}, Z)")}, "ansible_playbook": v["playbook"],
            "deployment_tier": prop.get("deployment_tier", "platform"),
            "portainer_agent": str(prop.get("portainer_agent", "false")) == "true"}
    if "package_cache_variable" in v:
        doc["apt_cacher_host"] = "${%s}" % v["package_cache_variable"]
    elif "apt_cacher_host" in prop:
        doc["apt_cacher_host"] = prop["apt_cacher_host"]
    if str(prop.get("docker_enabled")) == "false":
        doc["docker_enabled"] = False
    mount = lambda extra: extra | {"mutation_policy": "grow-only", "resize_control_plane": "operational"}
    for size_, backup in query("[S, B]", f"docker_volume({service}, S, B)"):
        doc["docker_mount"] = mount({"logical_name": "docker-data", "path": "/var/lib/docker", "size": str(size_),
                                     "backup_policy": backup})
    for name, path, size_, backup in query("[N, P, S, B]", f"data_volume({service}, N, P, S, B)"):
        doc["extra_mount"] = mount({"logical_name": name, "path": path, "size": str(size_),
                                    "profile": v.get("data_volume_profile", "durable-default"), "backup_policy": backup})
    return yaml.safe_dump(doc, sort_keys=False)


TERRAGRUNT = '''include "root" {
  path = find_in_parent_folders()
}

terraform {
  source = "${get_repo_root()}/terraform/lxc//"
}

inputs = {
  stack_name      = basename(get_terragrunt_dir())
  stack_yaml_path = "${get_repo_root()}/terraform/lxc/stacks/${basename(get_terragrunt_dir())}/stack.yaml"
  generated_dir   = get_terragrunt_dir()
}
'''


def flow_files(service: str) -> dict:
    """One file per destination: records into this guest, and those it causes in other guests' files."""
    files, seen = {}, set()
    rows = query("[D, S, Host, From, Name, Pr, P, W, Why]",
                 f"guest(D), connects(S, D, Pr, P, W, Why), (D == {service} ; S == {service}), "
                 "source_name(S, From), port_name(D, Pr, P, Name), value(D, hostname, Host)")
    for destination, source, host, origin, name, protocol, port, when, why in rows:
        if (host, origin, protocol, port) in seen:
            continue
        seen.add((host, origin, protocol, port))
        files.setdefault(host, []).append({
            "id": f"fw-{origin}--{host}--{protocol}-{port}", "from": origin, "service": name, "why": why,
            "status": "proposed", "trigger": "deploy-time" if when == "deploy" else "runtime",
            "evidence": [f"spec/network.pl connects({source}, {destination}, {protocol}, {port}, {when}, ...)"]})
    return {host: yaml.safe_dump({"destination": host, "flows": records}, sort_keys=False)
            for host, records in files.items()}


def network_rules(service: str) -> str:
    out = "# Outbound and router rules\n\nThese have no file format in the target repository yet.\n"
    for title, heads, rows in (
            ("Outbound (guest firewall)", ["to", "protocol", "port", "when", "why"],
             query("[T, Pr, P, W, Why]", f"allowed_out({service}, T, Pr, P, W, Why), (atom(T) -> true ; true)")),
            ("Router rules", ["from", "to", "protocol", "port"],
             query("[F, T, Pr, P]", f"router_rule(F, T, Pr, P), (F == {service} ; T == {service})"))):
        cells = lambda row: "| " + " | ".join(str(c) for c in row) + " |\n"
        out += f"\n## {title}\n\n" + cells(heads) + cells(["---"] * len(heads)) + "".join(map(cells, rows))
    return out


def literal_template(text: str, v: dict) -> str:
    """Fill the spec's <...> placeholders; an address is looked up, never written."""
    address = "{{ lookup('env', '%s') }}" % v["address_variable"].upper()
    fill = {"guest address": address} | {k.replace("_", " "): str(x) for k, x in v.items() if k != "address"}
    return re.sub(r"<([a-z][a-z ]*)>", lambda m: fill.get(m[1], m[0]), text)


def secrets_manifest(service: str) -> str:
    entries = {}
    for entry in column("E", f"secret_entry({service}, E)"):
        entries[entry] = {"fields": column("F", f"store_entry('{entry}', F, _)")}
    return json.dumps({"entries": entries, "profiles": {NODE: {"entries": list(entries)}}}, indent=2) + "\n"


def generate(service: str, task: int) -> tuple[dict, list]:
    v = values(service)
    stack, host = v["stack"], v["hostname"]
    variable, address = v["address_variable"], v["address"]
    base = "terraform/lxc"
    cautions = "".join(f"# CAUTION: {text}\n" for text in column("T", "wiring_caution(secret_entry, T)"))
    out = {
        f"{base}/stacks/{stack}/stack.yaml": stack_yaml(service, v),
        f"{base}/environments/{NODE}/{stack}/terragrunt.hcl": TERRAGRUNT,
        f"{base}/flows/guests.yaml": yaml.safe_dump([{"name": host, "node": v["node"], "vmid": v["vmid"],
                                                     "zone": v["conntrack_zone"], "blocking": True}], sort_keys=False),
        f".env.{NODE}": f"export {variable.upper()}='{address}'\nexport TF_VAR_{variable}='{address}'\n",
        "additions/terraform/lxc/variables.tf":
            f'variable "{variable}" {{\n  description = "IP address for {host}"\n  type        = string\n'
            '  default     = ""\n}\n',
        "additions/terraform/lxc/main.tf": f"# add to local.stack_template_vars\n{variable} = var.{variable}\n",
        "additions/secrets/manifest.json": secrets_manifest(service),
        "additions/secrets/CAUTIONS.md": cautions,
        "network-rules.md": network_rules(service),
    }
    for destination, body in flow_files(service).items():
        out[f"{base}/flows/to/{destination}.yaml"] = body
    for name, body in query("[N, T]", f"policy({service}, N, T)"):
        out[f"policies/{name}.hcl"] = body + "\n"
    for path, body in query("[P, T]", f"file_content({service}, P, T)"):
        out[f"{base}/ansible/files/{host}{path}.j2"] = literal_template(body, v)

    missing = []
    for label, goal in (("playbook step", f"step({service}, A, B)"), ("store identity", f"auth_role({service}, P, A, B)"),
                        ("smoke test", f"smoke_test({service}, A)"), ("operator step", f"operator_step({service}, A)")):
        found = query("[x]", goal) if query("[x]", f"current_predicate({goal.split('(')[0]}/_)") else []
        if found:
            missing.append(f"- {len(found)} x {label}: stated as prose")
    if task == 5:
        missing.append("- the generator, configure and seed scripts (bootstrap/3, store_rule/1): stated as prose")
    missing.append("- STACK_CONTRACT.md: the spec holds no purpose or interface text to render")
    out["NOT-GENERATED.md"] = "# Left to a person or a model\n\n" + "\n".join(missing) + "\n"
    return out, missing


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("task", type=int, choices=sorted(t for t, (s, _) in TASKS.items() if s))
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists() and any(args.out.iterdir()):
        raise SystemExit(f"{args.out} is not empty")
    files, missing = generate(TASKS[args.task][0], args.task)
    for name, body in files.items():
        (args.out / name).parent.mkdir(parents=True, exist_ok=True)
        (args.out / name).write_text(body)
    print(f"{len(files)} files written to {args.out}; not generated: {len(missing)} kinds of item")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
