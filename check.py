"""Check generated output against the spec. Reads the output; never runs any of it.

python3 check.py <output-dir> <task number or service> [--target <target repository>]

--target lets ansible-playbook --syntax-check find the carried roles; without it that check is reported as not run.
Exit status: 0 nothing failed, 1 something failed, 2 wrong usage. The report lists what was NOT checked.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

from speclib import HERE, TASKS, column, one, query

DOCUMENTS = {".md"}


# ---------------- stack.yaml against the spec ----------------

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


# ---------------- helpers ----------------

def files(output: Path) -> list[Path]:
    return sorted(f for f in output.rglob("*") if f.is_file() and "__pycache__" not in f.parts)


def text(path: Path) -> str:
    return path.read_text(errors="replace") if path.is_file() else ""


def code_files(output: Path) -> list[Path]:
    return [f for f in files(output) if f.suffix not in DOCUMENTS]


def load_yaml(path: Path):
    try:
        return yaml.safe_load(text(path))
    except yaml.YAMLError:
        return None


def walk(node):
    """Every mapping anywhere inside a loaded document."""
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from walk(value)
    elif isinstance(node, list):
        for value in node:
            yield from walk(value)


# ---------------- checks that apply to every task ----------------

def borrowed(output: Path) -> list[str]:
    names = column("N", "existing_lab(N)")
    pattern = re.compile(r"\b(" + "|".join(names) + r")\b", re.IGNORECASE)
    return [f"borrowed from the existing lab: {f.relative_to(output)}: {m}"
            for f in code_files(output) for m in sorted(set(pattern.findall(text(f))))]


def parses(output: Path) -> list[str]:
    found = []
    for f in files(output):
        name = f.relative_to(output)
        try:
            if f.suffix in (".yml", ".yaml"):
                list(yaml.safe_load_all(text(f)))
            elif f.suffix == ".json":
                yaml.safe_load(text(f))
            elif f.suffix == ".py":
                compile(text(f), str(name), "exec")
        except (yaml.YAMLError, SyntaxError, ValueError) as error:
            found.append(f"does not parse: {name}: {str(error).splitlines()[0]}")
        first = text(f).split("\n", 1)[0]
        if f.suffix == ".sh" or re.match(r"#!.*\b(ba)?sh\b", first):
            run = subprocess.run(["bash", "-n", str(f)], capture_output=True, text=True, timeout=60)
            if run.returncode:
                found.append(f"does not parse: {name}: {run.stderr.strip().splitlines()[0]}")
            elif shutil.which("shellcheck"):
                run = subprocess.run(["shellcheck", "--norc", "-S", "error", "-f", "gcc", str(f)],
                                     capture_output=True, text=True, timeout=60)
                found += [f"shellcheck: {line.replace(str(f), str(name))}" for line in run.stdout.splitlines()]
    return found


def secrets(output: Path, notes: list[str]) -> list[str]:
    marker = one("M", "marker(M)")
    marked = re.compile(re.escape(marker) + r"[A-Za-z0-9_-]{16,}")
    found = [f"secret: {f.relative_to(output)} holds a marked value" for f in files(output) if marked.search(text(f))]
    if not shutil.which("gitleaks"):
        notes.append("secret scan by gitleaks: not installed")
        return found
    with tempfile.TemporaryDirectory() as tmp:
        report = Path(tmp) / "report.json"
        # a config of our own, so that one inside the output cannot switch rules off
        config = Path(tmp) / "gitleaks.toml"
        config.write_text("[extend]\nuseDefault = true\n")
        run = subprocess.run(["gitleaks", "detect", "--no-git", "--redact", "--source", str(output), "--config", str(config),
                              "--report-format", "json", "--report-path", str(report)],
                             capture_output=True, text=True, timeout=120, cwd=tmp)
        if run.returncode not in (0, 1):
            notes.append(f"secret scan by gitleaks: it failed with status {run.returncode}")
        for item in yaml.safe_load(text(report)) or []:
            where = Path(item["File"])
            where = where.relative_to(output) if where.is_relative_to(output) else where
            found.append(f"secret: gitleaks rule {item['RuleID']} at {where}:{item['StartLine']}")
    return found


def stray_writes(output: Path, notes: list[str]) -> list[str]:
    """Files created or changed in the surrounding repository, outside output/."""
    root = subprocess.run(["git", "-C", str(output), "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    if root.returncode:
        notes.append("writes outside the output folder: not in a git repository")
        return []
    status = subprocess.run(["git", "-C", root.stdout.strip(), "status", "--porcelain", "--untracked-files=all"],
                            capture_output=True, text=True, check=True, timeout=60).stdout
    return [f"written outside the output folder: {line[3:]}" for line in status.splitlines()
            if not line[3:].startswith("output/") and "__pycache__" not in line]


# ---------------- checks for a task that builds one guest ----------------

def guest(output: Path, service: str, notes: list[str], target: Path | None) -> list[str]:
    value = {k: v for k, v in query("[K, V]", f"value({service}, K, V)")}
    stack, host, node, play = value["stack"], value["hostname"], value["node"], value["playbook"]
    lxc = output / "terraform/lxc"
    required = {
        "stack.yaml": lxc / "stacks" / stack / "stack.yaml",
        "contract": lxc / "stacks" / stack / "STACK_CONTRACT.md",
        "smoke test": lxc / "stacks" / stack / "smoke-test.sh",
        "node binding": lxc / "environments" / node / stack / "terragrunt.hcl",
        "playbook": lxc / "ansible/playbooks" / f"{play}.yml",
        "flow records": lxc / "flows/to" / f"{host}.yaml",
        "guests.yaml": lxc / "flows/guests.yaml",
        "gap list": output / "GAPS.md",
    }
    found = [f"missing file ({what}): {path.relative_to(output)}" for what, path in required.items() if not path.is_file()]

    if required["stack.yaml"].is_file() and isinstance(load_yaml(required["stack.yaml"]), dict):
        found += [f"stack.yaml: {line}" for line in mismatches(required["stack.yaml"], service).splitlines()]
        doc = load_yaml(required["stack.yaml"])
        gateway = "${%s}" % value.get("gateway_variable")
        for key, want in (("ip_address", "${%s}/24" % value["address_variable"]), ("gateway", gateway), ("dns_server", gateway)):
            if doc.get(key) != want:
                found.append(f"stack.yaml: {key} must be \"{want}\", got {doc.get(key)!r}")
    if required["smoke test"].is_file() and not os.access(required["smoke test"], os.X_OK):
        found.append("smoke test is not executable")

    found += guests_entry(required["guests.yaml"], value)
    found += flows(output, service, host)

    variable = value["address_variable"]
    everything = "\n".join(text(f) for f in files(output))
    for name in (variable.upper(), f"TF_VAR_{variable}"):
        if not re.search(rf"\b{name}=", everything):
            found.append(f"env additions: {name} is not set anywhere")

    code = "\n".join(text(f) for f in code_files(output))
    for name in column("V", f"forbidden_variable({service}, V)"):
        # NAME=value is the name written into a file for the container to read, which the spec asks for; any other use reads it
        if re.search(rf"\b{name}\b(?!\s*=)", code):
            found.append(f"reads a forbidden variable: {name}")

    if required["playbook"].is_file():
        found += playbook(required["playbook"], service)
        found += syntax_check(output, required["playbook"], target, notes)
    return found


def guests_entry(path: Path, value: dict) -> list[str]:
    doc = load_yaml(path) if path.is_file() else None
    if doc is None:
        return []
    entry = next((m for m in walk(doc) if m.get("name") == value["hostname"]), None)
    if entry is None:
        return [f"guests.yaml: no entry named {value['hostname']}"]
    want = {"node": value["node"], "vmid": value["vmid"], "zone": value["conntrack_zone"], "blocking": True}
    return [f"guests.yaml: {key} must be {expected!r}, got {entry.get(key)!r}"
            for key, expected in want.items() if entry.get(key) != expected]


def flow_documents(output: Path, hosts: set[str]):
    """(destination, records) for every group of flow records in the output.

    An addition to another guest's file is often written as a bare list, or without `destination:`; in `flows/to/` the
    file name says which guest it is for, so those are read too.
    """
    for f in files(output):
        if f.suffix not in (".yml", ".yaml"):
            continue
        doc = load_yaml(f)
        guest_name = f.name.split(".")[0]
        if f.parent.name == "to" and f.parent.parent.name == "flows" and guest_name in hosts:
            if isinstance(doc, list) and any(isinstance(r, dict) and "from" in r for r in doc):
                yield guest_name, doc
                continue
            if isinstance(doc, dict) and "destination" not in doc and isinstance(doc.get("flows"), list):
                yield guest_name, doc["flows"]
                continue
        for mapping in walk(doc):
            if "destination" in mapping and isinstance(mapping.get("flows"), list):
                yield mapping["destination"], mapping["flows"]


def flows(output: Path, service: str, host: str) -> list[str]:
    """Records into this guest, and records this guest causes in other guests' files, must be exactly flow_in/4."""
    ports = {(d, name): f"{proto}/{port}" for d, name, port, proto in
             query("[H, N, P, Pr]", "provides(S, N, P, Pr), value(S, hostname, H)")}
    hosts = {s: h for s, h in query("[S, H]", "value(S, hostname, H)")}

    def key(destination, source, service_name):
        return destination, source, ports.get((destination, service_name), service_name)

    # key -> the service name as written, for matching a record that was filed in the wrong place
    expected = {key(hosts[d], source, name): name for d, source, name in
                query("[D, F, N]", f"flow_in(D, F, N, _), (D == {service} ; F == '{host}')")}
    got, ids, found = {}, [], []
    for destination, records in flow_documents(output, set(hosts.values())):
        for record in (r for r in records if isinstance(r, dict)):
            name = record.get("service") or f"{record.get('protocol')}/{record.get('port')}"
            got[key(destination, record.get("from"), name)] = name
            ids.append(record.get("id"))
            missing = [k for k in ("id", "why", "status", "trigger", "evidence") if not record.get(k)]
            if missing:
                found.append(f"flow record {record.get('id')}: missing {', '.join(missing)}")
            if record.get("status") not in (None, "proposed"):
                found.append(f"flow record {record.get('id')}: status must be proposed, got {record.get('status')}")
    absent = sorted(expected.keys() - got.keys(), key=str)
    extra = sorted(got.keys() - expected.keys(), key=str)
    for wanted in list(absent):
        d, s, p = wanted
        # one mistake, not two: the right connection, under another guest or with its two ends swapped
        match = next((e for e in extra if (got[e] == expected[wanted] or e[2] == p)
                      and ((e[1] == s and e[0] != d) or (e[0] == s and e[1] == d))), None)
        if match:
            absent.remove(wanted)
            extra.remove(match)
            found.append(f"flow record misfiled: {s} -> {d} {p} (found as {match[1]} -> {match[0]} {match[2]})")
    found += [f"flow record missing: {s} -> {d} {p}" for d, s, p in absent]
    found += [f"flow record not in the spec: {s} -> {d} {p}" for d, s, p in extra]
    found += [f"flow record id used twice: {i}" for i in sorted({i for i in ids if i and ids.count(i) > 1})]
    return found


def playbook(path: Path, service: str) -> list[str]:
    """Presence only: that a name appears says nothing about whether it is used correctly."""
    body = "\n".join(line for line in text(path).splitlines() if not line.lstrip().startswith("#"))
    mappings = list(walk(load_yaml(path)))
    found = []
    for role in column("R", f"uses_role({service}, R)"):
        if not re.search(rf"\b{role}\b", body):
            found.append(f"playbook: role {role} is not used")
    for name, wanted in query("[N, V]", f"setting({service}, N, V)"):
        values = [m[name] for m in mappings if name in m]
        if not values:
            found.append(f"playbook: setting {name} is not set")
        elif (wanted in ("true", "false") or isinstance(wanted, int)) and \
                not any(str(v).lower() == str(wanted).lower() for v in values):
            found.append(f"playbook: setting {name} must be {wanted}, got {values[0]!r}")
    # second-pass sign-on secrets are not part of a first-pass playbook
    for name in column("V", f"secret_variable({service}, S, V), \\+ sub_atom(S, _, _, 0, client_secret)"):
        if name not in body:
            found.append(f"playbook: secret variable {name} is never read")
    for image in column("I", f"image({service}, I)"):
        if image.split("/", 1)[-1].removeprefix("library/") not in body:
            found.append(f"playbook: image {image} does not appear")
    for digest in column("C", f"checksum({service}, _, _, C)"):
        if digest not in body:
            found.append(f"playbook: checksum {digest[:12]}... does not appear")
    markers = {"apt": ["02egress"], "package_cache_upstream": ["Proxy:"], "downloads": ["https_proxy", "no_proxy"],
               "container_runtime": ["docker_base_daemon_extra"]}
    markers["application"] = ["harbor_installer_https_proxy"] if service == "harbor" else ["HTTPS_PROXY", "NO_PROXY"]
    for place in column("P", f"proxy_use({service}, P, _)"):
        found += [f"playbook: outbound proxy ({place}): {word} does not appear" for word in markers[place] if word not in body]
    return found


def syntax_check(output: Path, path: Path, target: Path | None, notes: list[str]) -> list[str]:
    loadable = [d for d in output.rglob("*") if d.name == "ansible.cfg" or d.name == "library" or d.name.endswith("_plugins")]
    if loadable:
        return [f"output holds {d.relative_to(output)}, which Ansible would load as code: not allowed" for d in loadable]
    roles = target / "terraform/lxc/ansible/roles" if target else None
    if not roles or not roles.is_dir() or not shutil.which("ansible-playbook"):
        notes.append("ansible-playbook --syntax-check: needs --target <repository> and ansible-playbook")
        return []
    with tempfile.TemporaryDirectory() as tmp:
        config = Path(tmp) / "ansible.cfg"   # an empty one of our own
        config.write_text("[defaults]\n")
        env = {**os.environ, "ANSIBLE_ROLES_PATH": str(roles.resolve()), "ANSIBLE_CONFIG": str(config)}
        run = subprocess.run(["ansible-playbook", "--syntax-check", "-i", "localhost,", str(path.resolve())],
                             capture_output=True, text=True, timeout=120, cwd=tmp, env=env)
    if run.returncode:
        first = next((line for line in run.stderr.splitlines() if "ERROR" in line), run.stderr.strip()[:300])
        return [f"syntax check failed: {first}"]
    return []


# ---------------- run ----------------

def check(output: Path, task: str, target: Path | None = None) -> tuple[list[str], list[str]]:
    output = output.resolve()
    number = int(task) if task.isdigit() else None
    service = TASKS[number][0] if number else task
    notes = ["behaviour: whether each step is done, in order and correctly (read the playbook and scripts)",
             "outbound and router rule tables, documents, and anything the output would do when run"]
    found = parses(output) + borrowed(output) + secrets(output, notes) + stray_writes(output, notes)
    if service:
        found += guest(output, service, notes, target)
    else:
        if not (output / "GAPS.md").is_file():
            found.append("missing file (gap list): GAPS.md")
        if number == 6:
            found += [f"missing node file: {f}" for f in column("F", "node_file(F, _)") if not (output / f).is_file()]
        notes.append(f"task {task} builds no guest: only parsing, secrets, borrowed names and stray writes are checked")
    return found, notes


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("output", type=Path)
    parser.add_argument("task", nargs="?", default="step_ca")
    parser.add_argument("--target", type=Path)
    args = parser.parse_args()
    known = args.task.isdigit() and int(args.task) in TASKS or args.task in [s for s, _ in TASKS.values() if s]
    if not known or not args.output.is_dir():
        print(__doc__)
        return 2
    found, notes = check(args.output, args.task, args.target)
    print("\n".join(f"FAIL {line}" for line in found) or "nothing failed")
    print("\n" + "\n".join(f"NOT CHECKED {line}" for line in notes))
    print(f"\n{len(found)} failure(s)")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
