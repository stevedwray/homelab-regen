"""Throwaway credentials for one ladder run, from the spec's ladder_env/4 facts. Same rules as validation/synthetic_env.py: random,
never reused, nothing from the lab. Writes env.sh (0600) and one <key>.secret file per secret the acceptance tests need."""
import secrets
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from speclib import query  # noqa: E402


# What a variable of kind `value` holds in a run: a name under a reserved domain and paths the guest runner fills (ladder/guest_l3.py).
VALUES = {"APP_HOST_NAME": "app.ladder.test", "APP_TLS_CERT_FILE": "/etc/ladder-tls/app.crt", "APP_TLS_KEY_FILE": "/etc/ladder-tls/app.key"}


def build(service: str, out: Path) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    keys = {name: key for key, name in query("[K, V]", f"secret_variable({service}, K, V)")}
    lines, written = [], []
    for name, kind, _note in query("[N, K, T]", f"ladder_env({service}, N, K, T)"):
        value = secrets.token_urlsafe(24) if kind == "secret" else VALUES[name] if kind == "value" else "10.99.0.30"
        lines.append(f"export {name}='{value}'")
        if name in keys:
            (out / f"{keys[name]}.secret").write_text(value)
            (out / f"{keys[name]}.secret").chmod(0o600)
            written.append(keys[name])
    (out / "env.sh").write_text("\n".join(sorted(lines)) + "\n")
    (out / "env.sh").chmod(0o600)
    return {"defined_by_spec": sorted(l.split("=")[0][7:] for l in lines), "added": [], "secrets_written": sorted(written)}
