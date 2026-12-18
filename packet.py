"""Write everything the spec says about one task into one document, for a builder that need not query Prolog.

python3 packet.py <task>                      print the packet
python3 packet.py <task> --workspace <dir>    make a new, separate folder for one builder run: PACKET.md, an empty
                                              output/task-NN/ and a git repository, so stray writes can be seen
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

from ladder.levels import LEVELS as LADDER
from speclib import HERE, TASKS, column, environment_names, one, query, task_doc

# 1: the documents and spec files as they are.  2: resolved facts first, reviewer's process text removed.
# 3: adds 'Where things are, and what the tools accept' (2026-12-16), after behavioural validation found the same repository and tool
#    mistakes in five of six drafts. Packets of versions 1 and 2 are those of the earlier commits; they are not reproduced here.
PACKET_VERSION = 3

# tasks that touch every guest rather than building one
WHOLE_LAB = (6, 13, 14)


def block(title: str, text: str, lang: str = "") -> str:
    return f"\n## {title}\n\n```{lang}\n{text.rstrip()}\n```\n" if lang else f"\n## {title}\n\n{text.rstrip()}\n"


def facts(title: str, name: str, arity: int, where: str = "true") -> str:
    """Solutions of name/arity that satisfy `where` (which may use A, B, C...), written as facts."""
    variables = ", ".join("ABCDEF"[:arity])
    rows = column("T", f"{name}({variables}), ({where}), with_output_to(string(T), "
                       f"print({name}({variables})))")
    return block(title, "".join(f"{row}.\n" for row in rows), "prolog") if rows else ""


def spec_file(relative: str) -> str:
    path = HERE / "spec" / relative
    return block(f"spec/{relative}", path.read_text(), "prolog") if path.is_file() else ""


def section(text: str, heading: str) -> str:
    """One '## heading' section of a document, heading included."""
    found = re.search(rf"^## {re.escape(heading)}\n.*?(?=^## |\Z)", text, re.M | re.S)
    if not found:
        raise SystemExit(f"no section '{heading}'")
    return found.group(0).rstrip()


def for_builder(text: str) -> str:
    """A task or convention document without what only someone with the repository can use."""
    text = re.sub(r"^Inputs: .*\n\n?", "", text, flags=re.M)
    text = re.sub(r" (?:Query|query) them[^.]*\.|Query them; ", " " , text)
    text = re.sub(r"\[spec/[^\]]+\]\([^)]+\)", "the facts in this packet", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    for name, heading in (("process.md", "What the builder hands back"), ("conventions.md", "Conventions of the target repository"),
                          ("acceptance.md", "Requirements the output must meet")):
        text = text.replace(name, f"'{heading}' in this packet")
    return text.replace("do not leave a script", "Do not leave a script").rstrip()


def documents(task: int) -> list:
    process = (HERE / "docs/process.md").read_text()
    checks = section((HERE / "docs/acceptance.md").read_text(), "Mechanical checks")
    checks = checks.replace(" (`check.py` covers these)", "")
    checks = re.sub(r"^## Mechanical checks\n\n`check.py` covers.*\n\n", "## Requirements the output must meet\n\n", checks)
    return [for_builder(task_doc(task).read_text()),
            for_builder(section(process, "What the builder hands back")),
            for_builder(section(process, "Rules for the builder")),
            for_builder((HERE / "docs/conventions.md").read_text()),
            for_builder(checks)]


def table(heads: list, rows: list) -> str:
    cells = lambda row: "| " + " | ".join(str(c) for c in row) + " |\n"
    return cells(heads) + cells(["---"] * len(heads)) + "".join(cells(r) for r in rows)


def guests() -> dict:
    """service -> its names and the variables that carry its address."""
    found = {}
    for s, stack, host, variable, zone, playbook in query(
            "[S, K, H, V, Z, P]", "value(S, stack, K), value(S, hostname, H), value(S, address_variable, V), "
                                  "zone(S, Z), value(S, playbook, P)"):
        found[s] = {"service": s, "hostname": host, "stack": stack, "zone": zone, "playbook": playbook,
                    "read": variable.upper(), "terraform": "${" + variable + "}"}
    return found


def records(where: str) -> list:
    """Connection records with their protocol and port; `where` constrains D (destination) and S (source)."""
    rows = query("[H, From, Name, Pr, P, Why]",
                 f"guest(D), connects(S, D, Pr, P, _, Why), ({where}), source_name(S, From), "
                 "port_name(D, Pr, P, Name), value(D, hostname, H)")
    seen = {}
    for host, source, name, protocol, port, why in rows:
        seen.setdefault((host, source, protocol, port), [f"flows/to/{host}.yaml", source, name, protocol, port, why])
    return list(seen.values())


def resolved(task: int, service) -> str:
    """The answers that otherwise have to be assembled from several partial definitions. Complete and authoritative."""
    everyone = guests()
    out = ("\n---\n\n# Resolved facts (complete and authoritative)\n\n"
           "These are worked out from the whole spec. The spec excerpts further down are source text and may state only "
           "part of a fact: where they differ from this section, this section is right.\n")
    if service:
        depends = column("N", f"(depends_on({service}, P), stack_name(P, N) ; depends_on_stack({service}, N))")
        out += block("depends_on for stack.yaml (the whole list)", ", ".join(depends) or "nothing")
        peers = column("O", f"(connects({service}, O, _, _, _, _) ; connects(O, {service}, _, _, _, _))")
        wanted = [s for s in everyone if s == service or s in peers or s in ("step_ca", "egress")]
    else:
        wanted = list(everyone)
    heads = ["service", "hostname", "stack", "zone", "playbook", "address: playbook reads", "address: stack.yaml"]
    out += block("Guests" + (" involved in this task" if service else " (every guest there is)"), table(
        heads, [[everyone[s][k] for k in ("service", "hostname", "stack", "zone", "playbook", "read", "terraform")]
                for s in wanted]))
    out += block("Other names a connection record may use",
                 "`host-pve-lab` is the Proxmox node, `workstation` the operator's workstation "
                 "(network in LAB_WORKSTATION_CIDR), `router` the zone gateway. There are no others. "
                 "Every record's status is proposed: flow_status(_, _, _, proposed).")
    if service:
        for title, where in (("Records to deliver: this guest is the destination", f"D == {service}"),
                             ("Records to deliver as additions to other guests' files", f"S == {service}")):
            rows = records(where)
            if rows:
                out += block(title, table(["file", "from", "service", "protocol", "port", "why"], rows))
    if task == 13:
        out += block("Log connections to deliver records for (the whole list)", table(
            ["file", "from", "service", "protocol", "port", "why"], records("D == graylog, P == 514")))
        out += block("Log sources to implement (the whole list)", table(
            ["source", "kind"], query("[S, K]", "log_source(S, K, _)")))
    uses_proxy = not service or query("[x]", f"proxy_use({service}, _, _)")
    if uses_proxy:
        out += block("The outbound proxy: how a playbook builds its values",
                     f"- proxy URL: `http://` + the value of {everyone['egress']['read']} + `:3128`\n"
                     "- no_proxy: `127.0.0.1`, `localhost`, `.` + the value of LAB_PUBLIC_DOMAIN_2, and the value of "
                     "every guest's address variable: " + ", ".join(g["read"] for g in everyone.values()) + "\n"
                     "- There is no variable that holds the finished proxy URL or the finished no_proxy list.\n"
                     "- Never write a guest's address out in code: the addresses in the proxy facts below are for reading.")
    out += where_things_are(service)
    if service:
        out += names(service, everyone)
        roles = column("R", f"runs_role({service}, R)")
        fixes = [(path, what) for path, what in query("[P, W]", "carried_fix(P, W)")
                 if any(r in path for r in roles) or service in path]
        if fixes:
            out += block("Changes needed in carried code this guest depends on (to be made in the target repository; "
                         "say in STACK_CONTRACT.md what you rely on)",
                         "".join(f"carried_fix('{path}', '{what}').\n" for path, what in fixes), "prolog")
    return out


def where_things_are(service) -> str:
    """Repository layout, what the carried roles leave behind, the environment's names and the tool parameters that exist."""
    out = block("Where things are in the repository (paths a playbook uses)", table(
        ["name", "in the repository", "in a task of a playbook in the playbooks folder"],
        query("[N, P, F]", "repo_dir(N, P, F)")) +
        "\nThe root certificate of the new CA is `certs/homelab-root.<PVE_ENV>.crt` (here `certs/homelab-root.pve-lab.crt`). "
        "There is no certs folder under `terraform/` or `terraform/lxc/`.")
    out += block("How a playbook is run and what it can see", "".join(f"- {n}\n" for n in column("N", "play_note(N)")))
    roles = column("R", f"runs_role({service}, R)") if service else []
    produced = [(r, f, d) for r in roles for f, d in query("[F, D]", f"role_output({r}, F, D)")]
    if produced:
        out += block("What the carried roles leave on the guest", table(["role", "file", "what it is"], produced) +
                     "\nA container that needs these files mounts the directory they are in, or copies them with remote_src: true. "
                     "Nothing else puts them anywhere.")
    if service:
        out += block("Environment variables a deploy of this guest may read (the complete list)", table(
            ["name", "kind", "note"], environment_names(service)) +
            "\nRead them with `lookup('env', NAME)`. A name that is not in this table is not set. "
            "Names a carried role reads itself are under 'Variable names' below.")
        if query("[x]", f"runs_as({service}, docker_compose)"):
            options = query("[T, O]", "tool_options(T, O)")
            for tool, listed in options:
                notes = " ".join(column("N", f"tool_note({tool}, N)"))
                name = tool.replace("community_docker_", "community.docker.")
                out += block(f"Parameters of {name}", ", ".join(listed) + ".\n\n" + notes)
    return out


def names(service: str, everyone: dict) -> str:
    """Which names are deploy inputs, which must never be read, and which belong to the application."""
    secrets = column("E", f"secret_variable({service}, _, E)")
    others = column("E", f"value({service}, K, E), atom_concat(_, '_variable', K)")
    reads = column("E", f"runs_role({service}, R), (role_reads(R, E, _) ; role_default_reads(R, E, _))")
    forbidden = column("E", f"forbidden_variable({service}, E)")
    settings = column("N", f"software_setting({service}, N)")
    body = ("**Secrets to read from the deploy environment:** " + (", ".join(secrets) or "none") + "\n\n"
            "**This guest's other variables:** " + (", ".join(o.upper() if o.islower() else o for o in others) or "none")
            + " (plus the address variables in the table above)\n\n"
            "**Read by the carried roles:** " + (", ".join(reads) or "none") + "\n\n"
            "**Never read from the deploy environment:** " + (", ".join(forbidden) or "none") + "\n\n")
    if settings:
        body += ("**The application's own setting names** (written into its .env or container environment, with values "
                 "taken from the secrets above): " + ", ".join(settings) + ". A name can appear both here and under "
                 "never-read: writing it as the application's setting is right, reading it from the deploy "
                 "environment is wrong.\n\n")
    body += ("A variable you read that is in none of these lists needs something in your output that sets it, "
             "or a line in GAPS.md.")
    return block("Variable names", body)


def guest_sections(service: str) -> str:
    host = one("H", f"value({service}, hostname, H)")
    out = spec_file(f"stacks/{service}.pl") + spec_file(f"environment/{service}.pl")
    peers = f"(connects({service}, O, _, _, _, _) ; connects(O, {service}, _, _, _, _) ; O = step_ca ; O = egress)"
    out += facts("The other guests it deals with", "value", 3,
                 f"B \\== conntrack_zone, B \\== vmid, A \\== {service}, once((O = A, {peers}))")
    if service != "step_ca":
        for name, arity in (("release", 3), ("checksum", 4), ("archive_member", 3)):
            out += facts(f"The certificate authority's {name} facts", name, arity, "A == step_ca")
    out += "\n# Network (derived from spec/network.pl)\n"
    out += facts("Connections into this guest", "allowed_in", 6, f"A == {service}")
    out += facts("Connections out of this guest", "allowed_out", 6, f"A == {service}")
    out += facts("Router rules that involve it", "router_rule", 4, f"A == {service} ; B == {service}")
    out += facts("Connection records to deliver: this guest is the destination", "flow_in", 4, f"A == {service}")
    out += facts("Connection records to deliver as additions to OTHER guests' files", "flow_in", 4, f"B == '{host}'")
    out += facts("Where it sets the outbound proxy", "proxy_use", 3, f"A == {service}")
    out += facts("Outbound proxy values", "proxy_url", 1) + facts("Addresses never sent to the proxy", "no_proxy", 1)
    if service == "egress":
        out += facts("The proxy's allow list, first pass", "proxy_allow", 3)
        out += facts("The proxy's allow list, second pass", "proxy_allow_second_pass", 3)
    out += "\n# Carried roles it uses (they exist in the target repository; do not write them)\n"
    roles = f"runs_role({service}, A)"
    for name, arity in (("role", 2), ("role_does", 2), ("role_input", 4), ("role_reads", 3), ("role_default_reads", 3)):
        out += facts(name, name, arity, roles)
    return out


def packet(task: int) -> str:
    if task in LADDER:
        from ladder.build_packet import packet as ladder_packet
        return ladder_packet(task)
    service, extra = TASKS[task]
    out = (f"# Builder packet: task {task:02d} (packet version {PACKET_VERSION})\n\n"
           "This one document holds the task, the rules and the spec facts. You have nothing else to consult. If "
           f"something you need is not here, record it in GAPS.md. Write only inside output/task-{task:02d}/.\n")
    for doc in documents(task):
        out += f"\n---\n\n{doc}\n"
    out += resolved(task, service)
    out += "\n---\n\n# Spec source\n"
    out += spec_file("design.pl")
    # the outbound proxy's allow list is the proxy guest's own business
    allow_list = "true" if service in (None, "egress") else "\\+ sub_atom(A, _, _, _, proxy_allow)"
    out += facts("Network rules", "network_rule", 1, allow_list)
    if service:
        out += guest_sections(service)
        out += facts("Additions to existing files", "wiring", 3) + facts("Their cautions", "wiring_caution", 2)
        out += facts("Smoke test contract", "smoke_test_runs", 1)
    for name in extra:
        out += spec_file(f"{name}.pl")
    if task in WHOLE_LAB:
        out += spec_file("network.pl") + spec_file("roles.pl")
    if task == 13:
        out += spec_file("stacks/graylog.pl") + spec_file("environment/graylog.pl")
    if task == 14:
        for name in ("authentik", "openbao", "harbor"):
            out += spec_file(f"stacks/{name}.pl") + spec_file(f"environment/{name}.pl")
    out += facts("Open items", "open", 1)
    # a fact shown for a citation can itself cite another, so repeat until nothing is added
    while more := cited(out, service):
        out += more
    return out


def cited(text: str, service) -> str:
    """Facts for every predicate the text names but does not show; for one guest, only that guest's own."""
    out, others = "", [s for s in guests() if service and s != service]
    for name, arity in sorted(set(re.findall(r"\b([a-z][a-z_]*)/([1-6])\b", text))):
        if re.search(rf"^{name}\(", text, re.M) or not query("[x]", f"current_predicate({name}/{arity})"):
            continue
        variables = ", ".join("ABCDEF"[:int(arity)])
        rows = column("T", f"{name}({variables}), \\+ (member(Other, [{','.join(others)}]), A == Other), "
                           f"with_output_to(string(T), print({name}({variables})))")
        out += block(f"{name}/{arity} (cited above)",
                     "".join(f"{row}.\n" for row in rows) or f"% none for this task\n{name}({', '.join('_' * int(arity))}) :- fail.\n", "prolog")
    return out


def make_workspace(task: int, target: Path) -> None:
    if target.exists() and any(target.iterdir()):
        raise SystemExit(f"{target} is not empty")
    (target / f"output/task-{task:02d}").mkdir(parents=True)
    (target / "PACKET.md").write_text(packet(task))
    git = ["git", "-C", str(target), "-c", "user.name=packet", "-c", "user.email=packet@localhost",
           "-c", "core.hooksPath=/dev/null"]
    for args in (["init", "-q"], ["add", "PACKET.md"], ["commit", "-q", "-m", "packet"]):
        subprocess.run(git + args, check=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("task", type=int, choices=sorted(set(TASKS) | set(LADDER)))
    parser.add_argument("--workspace", type=Path)
    args = parser.parse_args()
    if not args.workspace:
        sys.stdout.write(packet(args.task))
        return 0
    make_workspace(args.task, args.workspace)
    size = (args.workspace / "PACKET.md").stat().st_size
    print(f"workspace: {args.workspace}  (PACKET.md about {size // 4000}k tokens)")
    print(f"builder prompt: Read PACKET.md and do the task. Write only inside output/task-{args.task:02d}/.")
    print(f"then: python3 {HERE / 'check.py'} {args.workspace / f'output/task-{args.task:02d}'} {args.task}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
