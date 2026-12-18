"""The builder packet of a ladder task: the common rules, the level's task, the spec facts of that level only, the environment.

python3 -m ladder.build_packet <task>     (or packet.py <task>, which calls this for tasks 31 and later)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ladder.levels import HERE, LEVELS  # noqa: E402
from speclib import column, query  # noqa: E402

PACKET_VERSION = 3   # the same sections as the lab packet's version 3, cut to what a ladder task uses

LEGEND = """\
How to read the facts (each is one line of Prolog, `fact(Service, ...)`):

- `step(S, N, Text)`: numbered step N, to be done in that order.
- `runs_as(S, systemd | docker_compose)`: how the software runs.
- `provides(S, Name, Port, Protocol)`: a port it must serve.
- `data_volume(S, Name, Path, Size, Backup)`: a directory that holds data apart from the root disk.
- `image(S, Image)`: a container image that is already on the guest.
- `container_setting(S, ImagePart, Name)`: the container whose image holds ImagePart must receive the setting Name.
- `requires_secret(S, Name, Why)` and `secret_variable(S, Name, ENV_VARIABLE)`: a secret, and the environment variable it arrives in.
- `value(S, Key, Value)`: a value of this task.
- `excludes(S, Text)`: something not to do.
- `smoke_test(S, Text)`: how the result is looked at first.
- `caution(S, Text)`: a warning.
"""


def table(heads: list, rows: list) -> str:
    cells = lambda row: "| " + " | ".join(str(c) for c in row) + " |\n"
    return cells(heads) + cells(["---"] * len(heads)) + "".join(cells(r) for r in rows)


def environment(service: str) -> list:
    return query("[N, K, T]", f"ladder_env({service}, N, K, T)")


def facts(service: str, name: str, arity: int) -> str:
    variables = ", ".join(["S"] + list("BCDEF")[:arity - 1])
    rows = column("T", f"{name}({variables}), S == {service}, with_output_to(string(T), print({name}({variables})))")
    return "".join(f"{row}.\n" for row in rows)


def packet(task: int) -> str:
    level = LEVELS[task]
    service = level["service"]
    title = query("[T]", f"ladder_level({service}, _, T)")[0][0]
    out = (f"# Builder packet: task {task} (ladder level {level['level']}: {title}; packet version {PACKET_VERSION})\n\n"
           "This one document holds the task, the rules and the facts. You have nothing else to consult but the documentation "
           f"library if one is attached. If something you need is not here, record it in GAPS.md. Write only inside output/task-{task}/.\n")
    out += "\n---\n\n" + (HERE / "docs/ladder/common.md").read_text().replace("output/task-NN/", f"output/task-{task}/").rstrip() + "\n"
    out += "\n---\n\n" + (HERE / level["doc"]).read_text().rstrip() + "\n"
    out += "\n---\n\n# The facts\n\n" + LEGEND + "\n```prolog\n"
    for name, arity in (("runs_as", 2), ("provides", 4), ("data_volume", 5), ("image", 2), ("container_setting", 3), ("requires_secret", 3),
                        ("secret_variable", 3), ("value", 3), ("step", 3), ("excludes", 2), ("smoke_test", 2), ("caution", 2)):
        out += facts(service, name, arity)
    out += "```\n"
    out += "\n## Environment variables a deploy may read (the complete list)\n\n" + table(
        ["name", "kind", "note"], environment(service)) + (
        "\nRead them with `lookup('env', NAME)`. A name that is not in this table is not set.\n")
    if query("[x]", f"runs_as({service}, docker_compose)"):
        for tool, listed in query("[T, O]", "tool_options(T, O)"):
            notes = " ".join(column("N", f"tool_note({tool}, N)"))
            out += f"\n## Parameters of {tool.replace('community_docker_', 'community.docker.')}\n\n" + ", ".join(listed) + ".\n\n" + notes + "\n"
    return out


def main() -> int:
    if len(sys.argv) != 2 or int(sys.argv[1]) not in LEVELS:
        sys.exit(__doc__)
    sys.stdout.write(packet(int(sys.argv[1])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
