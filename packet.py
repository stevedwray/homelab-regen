"""Write everything the spec says about one task into one document, for a builder that need not query Prolog.

python3 packet.py <task>                      print the packet
python3 packet.py <task> --workspace <dir>    make a new, separate folder for one builder run: PACKET.md, an empty
                                              output/task-NN/ and a git repository, so stray writes can be seen
"""
import argparse
import subprocess
import sys
from pathlib import Path

from speclib import HERE, TASKS, column, one, query, task_doc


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


def guest_sections(service: str) -> str:
    host = one("H", f"value({service}, hostname, H)")
    out = spec_file(f"stacks/{service}.pl") + spec_file(f"environment/{service}.pl")
    out += block("Depends on (stack names, for stack.yaml)", ", ".join(
        column("N", f"(depends_on({service}, P), stack_name(P, N) ; depends_on_stack({service}, N))")) or "nothing")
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
    service, extra = TASKS[task]
    out = (f"# Builder packet: task {task:02d}\n\n"
           "This one document holds the task, the rules and the spec facts. You do not need the Prolog repository: where "
           "a document below says to query the spec or points at a file, the content is in this packet. If something you "
           f"need is not here, record it in GAPS.md. Write only inside output/task-{task:02d}/.\n")
    for doc in (task_doc(task), HERE / "docs/process.md", HERE / "docs/conventions.md", HERE / "docs/acceptance.md"):
        out += f"\n---\n\n{doc.read_text().rstrip()}\n"
    out += "\n---\n\n# Spec facts\n"
    out += spec_file("design.pl")
    out += facts("Network rules", "network_rule", 1)
    if service:
        out += guest_sections(service)
        out += facts("Additions to existing files", "wiring", 3) + facts("Their cautions", "wiring_caution", 2)
        out += facts("Smoke test contract", "smoke_test_runs", 1)
    for name in extra:
        out += spec_file(f"{name}.pl")
    if task in (6, 13, 14):
        out += spec_file("network.pl") + spec_file("roles.pl")
    if task == 13:
        out += spec_file("environment/graylog.pl")
    if task == 14:
        for name in ("authentik", "openbao", "harbor"):
            out += spec_file(f"stacks/{name}.pl") + spec_file(f"environment/{name}.pl")
    out += facts("Open items", "open", 1)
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
    parser.add_argument("task", type=int, choices=sorted(TASKS))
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
