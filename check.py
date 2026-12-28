"""Check generated output against the spec. Reads the output; never runs any of it.

python3 check.py <output-dir> <task number or service> [--target <target repository>]

--target lets ansible-playbook --syntax-check find the carried roles; without it that check is reported as not run.
Exit status: 0 nothing failed, 1 something failed, 2 wrong usage. The report lists every check as passed, failed,
untested or inapplicable, at one of three levels, and what was NOT checked at all:
  L1 structure      files parse, sit where they belong and are what they claim to be
  L2 specification  values, records and settings the spec states
  L3 static         the pieces connect: what is read is set, what is interpolated is defined, containers get their settings
Behaviour (L4) is never checked here. CHECKER_VERSION tells result sets apart.
"""
import argparse
import ast
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

import analyse
import ansible_yaml
import structure
from speclib import HERE, TASKS, column, one, query
import packet  # noqa: E402

DOCUMENTS = {".md"}
CHECKER_VERSION = 4
LEVELS = ("L1", "L2", "L3")
SERVICE_NAMES = {"goauthentik/server": ("server", "worker"), "postgres": ("postgresql", "postgres", "db")}


class Report:
    """Findings per check. A check that could not run is "untested", never silently passed."""

    def __init__(self):
        self.checks: dict[str, dict] = {}

    def add(self, level: str, name: str, found=(), status: str | None = None):
        entry = self.checks.setdefault(name, {"level": level, "found": [], "status": None})
        entry["found"] += list(found)
        if entry["found"]:
            entry["status"] = "failed"
        elif status:
            entry["status"] = status
        elif entry["status"] is None:
            entry["status"] = "passed"

    def failures(self) -> list[str]:
        return [line for entry in self.checks.values() for line in entry["found"]]

    def statuses(self) -> list[str]:
        return [f"{e['level']} {name}: {e['status']}" for name, e in sorted(self.checks.items(), key=lambda i: (i[1]["level"], i[0]))]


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
        return ansible_yaml.load(text(path))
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
    """Names of the existing lab anywhere outside comments and documents: they have no other legitimate meaning."""
    names = column("N", "existing_lab(N)")
    pattern = re.compile(r"\b((?:TF_VAR_)?(?:" + "|".join(names) + r"))\b", re.IGNORECASE)
    return [f"borrowed from the existing lab: {f.relative_to(output)}: {m}"
            for f in code_files(output) for m in sorted(set(pattern.findall(analyse.code(text(f)))))]


def forbidden(output: Path, service: str, inputs: dict[str, str]) -> list[str]:
    """Another guest's variables. Any use outside comments counts, except `NAME=value` written into a file, and except
    a name the software itself requires (software_setting/2), which counts only when the deploy reads it."""
    software = set(column("N", f"software_setting({service}, N)"))
    code = "\n".join(analyse.code(text(f)) for f in code_files(output))
    return [f"reads a forbidden variable: {name}" for name in column("V", f"forbidden_variable({service}, V)")
            if (name in inputs if name in software else re.search(rf"\b{name}\b(?!\s*=)", code))]


def parses(output: Path) -> list[str]:
    found = []
    for f in files(output):
        name = f.relative_to(output)
        try:
            if f.suffix in (".yml", ".yaml"):
                list(ansible_yaml.load_all(text(f)))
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
                # a file of assignments that is sourced, not run, has no shebang: tell shellcheck which shell
                shell = ["-s", "bash"] if analyse.only_assignments(text(f)) else []
                run = subprocess.run(["shellcheck", "--norc", *shell, "-S", "error", "-f", "gcc", str(f)],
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

def guest(output: Path, service: str, report: Report, inputs: dict[str, str]):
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
    # where a file is and what is in it are judged apart: a file in the wrong place is still read
    misplaced = {what: structure.locate(output, path) for what, path in required.items() if not path.is_file()}
    report.add("L1", "files", [
        f"misplaced file ({what}): {required[what].relative_to(output)} is at {there.relative_to(output)}" if there else
        f"missing file ({what}): {required[what].relative_to(output)}" for what, there in misplaced.items()])
    required = {what: misplaced.get(what) or path for what, path in required.items()}

    stack_file = required["stack.yaml"]
    if stack_file.is_file() and isinstance(load_yaml(stack_file), dict):
        found = [f"stack.yaml: {line}" for line in mismatches(stack_file, service).splitlines()]
        doc = load_yaml(stack_file)
        gateway = "${%s}" % value.get("gateway_variable")
        for key, want in (("ip_address", "${%s}/24" % value["address_variable"]), ("gateway", gateway), ("dns_server", gateway)):
            if doc.get(key) != want:
                found.append(f"stack.yaml: {key} must be \"{want}\", got {doc.get(key)!r}")
        report.add("L2", "stack.yaml", found)
    else:
        report.add("L2", "stack.yaml", status="untested")
    if required["smoke test"].is_file():
        report.add("L1", "smoke test", [] if os.access(required["smoke test"], os.X_OK) else ["smoke test is not executable"])

    report.add("L2", "guests.yaml", guests_entry(required["guests.yaml"], value),
               None if required["guests.yaml"].is_file() else "untested")
    report.add("L2", "flow records", flows(output, service, host))

    variable = value["address_variable"]
    everything = "\n".join(text(f) for f in files(output))
    report.add("L2", "env additions", [f"env additions: {name} is not set anywhere"
                                       for name in (variable.upper(), f"TF_VAR_{variable}")
                                       if not re.search(rf"\b{name}=", everything)])
    report.add("L3", "forbidden inputs", forbidden(output, service, inputs))
    report.add("L2", "repository and tools", tooling(output))

    plays = analyse.playbooks(output)
    named = [p for p in plays if p.stem == play]
    if named:                  # judged wherever it was put: a wrong place is already a "files" finding
        names = analyse.constants(plays)
        report.add("L2", "playbook content", playbook(named[0], service, names))
        report.add("L3", "execution order", structure.ordering(
            named[0], column("R", f"uses_role({service}, R)"), query("[N, T]", f"step({service}, N, T)"), names))
    else:
        report.add("L2", "playbook content", status="untested")
        report.add("L3", "execution order", status="untested")
    literal(output, service, report)
    containers(output, service, report)


def python_strings(source: str) -> list[str]:
    """The strings a Python file holds, as it would build them: adjacent literals joined, escapes resolved."""
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return []
    return [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)]


def literal(output: Path, service: str, report: Report):
    """Policies and fixed configuration text the spec gives word for word must appear as given."""
    squash = lambda t: re.sub(r"\s+", "", t).replace('\\"', '"')
    sources = [(f, text(f)) for f in code_files(output)]
    built = [v for f, t in sources if f.suffix == ".py" for v in python_strings(t)]
    body = squash("\n".join([t for _, t in sources] + built))
    found, any_ = [], False
    for name, wanted in query("[N, T]", f"policy({service}, N, T)"):
        any_ = True
        if not all(squash(line) in body for line in wanted.splitlines() if line.strip()):
            found.append(f"policy {name} is not written as the spec gives it")
    for path, wanted in query("[P, T]", f"file_content({service}, P, T)"):
        any_ = True
        lines = [l for l in wanted.splitlines() if l.strip() and "<" not in l]
        missing = [l for l in lines if squash(l) not in body]
        if missing:
            found.append(f"{path}: {len(missing)} of the spec's {len(lines)} fixed lines are absent")
    report.add("L2", "literal spec text", found, None if any_ else "inapplicable")


def containers(output: Path, service: str, report: Report):
    """Compose interpolations are defined, and each container receives the settings its software requires."""
    artifacts = analyse.written(output)
    composes = analyse.compose_files(artifacts)
    runs_compose = bool(column("S", f"runs_as({service}, docker_compose), S = yes"))
    if not composes:
        for name in ("compose variables", "container settings"):
            report.add("L3", name, status="untested" if runs_compose else "inapplicable")
        return
    envs = analyse.env_files(artifacts)
    defined = set().union(*envs.values()) if envs else set()
    report.add("L3", "compose variables",
               [f"{where}: ${{{name}}} is interpolated but no environment file the output writes defines it"
                for where, raw, _ in composes for name in analyse.undefined_interpolations(raw, defined)])
    wanted = query("[I, N]", f"container_setting({service}, I, N)")
    parsed = [(where, doc) for where, _, doc in composes if doc]
    if not wanted or not parsed:
        report.add("L3", "container settings", status="inapplicable" if not wanted else "untested")
        return
    found, seen = [], set()
    for where, doc in parsed:
        for key, spec in doc["services"].items():
            if not isinstance(spec, dict):
                continue
            image = str(spec.get("image", ""))
            for part, name in wanted:
                # an image given as a variable that cannot be resolved is matched on the service name instead
                if part in image or ("JINJA" in image and key in SERVICE_NAMES.get(part, ())):
                    seen.add((part, name))
                    have = analyse.container_variables(spec, envs)
                    if name not in have and f"{name}__FILE" not in have:
                        found.append(f"{where}: container {key} never receives {name}")
    missed = sorted({p for p, n in wanted} - {p for p, n in seen})
    report.add("L3", "container settings", found + [f"no container runs {p}" for p in missed])


def logging(output: Path, report: Report, inputs: dict[str, str]):
    """Task 13: what can be read from files about the log sources and their connections."""
    body = "\n".join(analyse.code(text(f)) for f in code_files(output))
    sources = query("[S, K]", "log_source(S, K, _)")
    hosts = {s: h for s, h in query("[S, H]", "value(S, hostname, H)")}
    report.add("L2", "forwarding role", [] if "rsyslog_forward" in body else ["rsyslog_forward is not used"])
    target = one("V", "value(graylog, address_variable, V)").upper()
    report.add("L3", "forwarding target", [] if target in inputs else [f"the log server address is never taken from {target}"])
    markers = {("openbao", "file"): ["/var/log/openbao/audit.log", "imfile"], ("harbor", "file"): ["/var/log/harbor", "imfile"],
               ("egress", "file"): ["local5"], ("pve-lab", "file"): ["/var/log/pve-firewall.log", "imfile"]}
    found = [f"log source {source} ({kind}): {word} does not appear" for source, kind in sources
             for word in markers.get((source, kind), []) if word not in body]
    if any(kind == "container" for _, kind in sources) and "docker_base_log_driver" not in body:
        found.append("log source containers: docker_base_log_driver does not appear")
    report.add("L2", "log sources", found)
    # a record may name the service or give the protocol and port: the same connection either way
    ports = {name: f"{protocol}/{port}" for name, port, protocol in query("[N, P, Pr]", "provides(graylog, N, P, Pr)")}
    meant = ports["graylog-syslog-tcp"]
    wanted = {(hosts["graylog"], source) for source, in query("[F]", "flow_in(graylog, F, 'graylog-syslog-tcp', _)")}
    got = set()
    for destination, records in flow_documents(output, set(hosts.values())):
        for r in (r for r in records if isinstance(r, dict)):
            name = str(r.get("service") or f"{r.get('protocol')}/{r.get('port')}")
            if ports.get(name, name) == meant:
                got.add((str(destination), str(r.get("from"))))
    report.add("L2", "flow records", [f"flow record missing: {s} -> {d} {meant}" for d, s in sorted(wanted - got)]
               + [f"flow record not in the spec: {s} -> {d} {meant}" for d, s in sorted(got - wanted)])
    report.add("L2", "every guest reached by a play", status="untested")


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
            # a builder can write a mapping or a list where a name belongs: keep it as text, so it is reported, not fatal
            name = str(record.get("service") or f"{record.get('protocol')}/{record.get('port')}")
            got[key(str(destination), str(record.get("from")), name)] = name
            ids.append(str(record.get("id")) if record.get("id") else None)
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


def playbook(path: Path, service: str, names: dict[str, str] | None = None) -> list[str]:
    """Presence only: that a name appears says nothing about whether it is used correctly."""
    body = "\n".join(line for line in text(path).splitlines() if not line.lstrip().startswith("#"))
    mappings = list(walk(load_yaml(path)))
    found = []
    for role in column("R", f"uses_role({service}, R)"):
        if not re.search(rf"\b{role}\b", body):
            found.append(f"playbook: role {role} is not used")
    for name, wanted in query("[N, V]", f"setting({service}, N, V)"):
        values = [analyse.resolve(str(m[name]), names or {}) if isinstance(m[name], str) else m[name]
                  for m in mappings if name in m]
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

def literal_addresses(output: Path) -> list[str]:
    """A guest's address written into code, where conventions and network.pl ask for the variable that carries it."""
    spec = {address: variable for address, variable in query("[A, V]", "value(S, address, A), value(S, address_variable, V)")}
    found = {}
    for f in code_files(output):
        if f.name.startswith(".env") or analyse.only_assignments(text(f)):   # an env file is where the value belongs
            continue
        for address, variable in spec.items():
            if re.search(rf"(?<![\d.]){re.escape(address)}(?![\d.])", analyse.code(text(f))):
                found.setdefault(address, f"address {address} is written out: read {variable.upper()} "
                                          f"({f.relative_to(output)})")
    return [found[a] for a in sorted(found)]


def tooling(output: Path) -> list[str]:
    """The repository layout and tool parameters the spec states (spec/repository.pl). Found by behavioural validation in 5 of 6 drafts."""
    found, allowed = [], {t: set(o) for t, o in query("[T, O]", "tool_options(T, O)")}
    depth = {n: f.count("/..") for n, f in query("[N, F]", "repo_dir(N, _, F)")}
    for path in analyse.playbooks(output):
        for mapping in walk(load_yaml(path)):
            for key, value in mapping.items():
                tool = "community_docker_" + str(key).split(".")[-1]
                if isinstance(value, dict) and tool in allowed:
                    found += [f"{path.name}: {key} has no parameter {p}" for p in value if p not in allowed[tool]]
            if mapping.get("until") is True:
                found.append(f"{path.name}: `until: true` never waits")
        for match in re.finditer(r"playbook_dir\s*\}\}((?:/\.\.)*)/certs\b", "\n".join(text(path).splitlines())):
            if match.group(1).count("/..") != depth["root_certificates"]:
                found.append(f"{path.name}: the certs folder is {depth['root_certificates']} levels above the playbooks folder, "
                             f"not {match.group(1).count('/..')}")
    return found


def unset(output: Path, task: int | None, inputs: dict[str, str]) -> list[str]:
    """A variable that is read, that neither the spec, the packet nor the output itself sets."""
    if task is None:
        return []
    said = packet.packet(task)
    known = {v.upper() for v in column("V", "value(_, address_variable, V) ; value(_, gateway_variable, V)")}
    everything = "\n".join(text(f) for f in files(output))
    optional = analyse.with_fallback(output)
    return [f"reads {name}, which nothing sets: not in the packet or the spec, and not defined by the output ({where})"
            for name, where in sorted(inputs.items())
            if name not in {"HOME", "PATH", "USER", "PWD", "BASH_SOURCE"} | optional and name.upper() not in known | {f"TF_VAR_{k}" for k in known}
            # the packet names http_proxy as a key a task sets; that sets nothing in the deploy's environment
            and (name.lower() in ("http_proxy", "https_proxy", "no_proxy")
                 or not re.search(rf"\b{name}\b", said, re.IGNORECASE))
            and not re.search(rf"^\s*(export\s+)?{name}=", everything, re.M)]


def assess(output: Path, task: str, target: Path | None = None) -> tuple[Report, list[str]]:
    output = output.resolve()
    number = int(task) if task.isdigit() else None
    service = TASKS[number][0] if number else task
    notes = ["behaviour (L4): whether each step is done, in order and correctly (read the playbook and scripts)",
             "outbound and router rule tables, documents, and anything the output would do when run"]
    report, inputs = Report(), analyse.deployment_inputs(output)
    report.add("L1", "parses", parses(output))
    report.add("L2", "existing lab", borrowed(output))
    report.add("L1", "secrets", secrets(output, notes))
    report.add("L1", "stray writes", stray_writes(output, notes))
    report.add("L3", "variables are set", unset(output, number, inputs))
    report.add("L2", "addresses from variables", literal_addresses(output))
    report.add("L1", "duplicate keys", structure.duplicate_keys(output))
    report.add("L3", "settings take effect", structure.ineffective_environment(output),
               None if analyse.playbooks(output) else "inapplicable")
    if service:
        guest(output, service, report, inputs)
    else:
        report.add("L1", "files", [] if (output / "GAPS.md").is_file() else ["missing file (gap list): GAPS.md"])
        if number == 6:
            report.add("L2", "node files", [f"missing node file: {f}" for f in column("F", "node_file(F, _)")
                                            if not (output / f).is_file()])
        if number == 13:
            logging(output, report, inputs)
        else:
            report.add("L2", "task content", status="untested")
    syntax_report(output, report, target, notes)
    return report, notes


def syntax_report(output: Path, report: Report, target: Path | None, notes: list[str]):
    plays = analyse.playbooks(output)
    if not plays:
        report.add("L1", "ansible syntax", status="inapplicable")
        return
    found, before = [], len(notes)
    for play in plays:
        found += [f"{play.relative_to(output)}: {line}" for line in syntax_check(output, play, target, notes)]
    del notes[before + 1:]
    report.add("L1", "ansible syntax", found, "untested" if len(notes) > before else None)


def check(output: Path, task: str, target: Path | None = None) -> tuple[list[str], list[str]]:
    report, notes = assess(output, task, target)
    return report.failures(), notes


from ladder.levels import LEVELS as LADDER_LEVELS  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("output", type=Path)
    parser.add_argument("task", nargs="?", default="step_ca")
    parser.add_argument("--target", type=Path)
    args = parser.parse_args()
    if args.task.isdigit() and int(args.task) in LADDER_LEVELS:
        from ladder.static import findings
        fails, notes = findings(args.output, int(args.task))
        print("\n".join(f"FAIL {l}" for l in fails) or "nothing failed")
        print("\n" + "\n".join(f"NOT CHECKED {l}" for l in notes))
        print(f"\n{len(fails)} failure(s)")
        return 1 if fails else 0
    known = args.task.isdigit() and int(args.task) in TASKS or args.task in [s for s, _ in TASKS.values() if s]
    if not known or not args.output.is_dir():
        print(__doc__)
        return 2
    report, notes = assess(args.output, args.task, args.target)
    found = report.failures()
    print("\n".join(f"FAIL {line}" for line in found) or "nothing failed")
    print("\n" + "\n".join(f"CHECK {line}" for line in report.statuses()))
    print("\n" + "\n".join(f"NOT CHECKED {line}" for line in notes))
    print(f"\n{len(found)} failure(s)")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
