#!/usr/bin/env python3
"""Calibration reference, API part (spec step 9 and 10). Written by hand against the live 2026.8.5 schema, independent of
every candidate. Creates only what is missing, so running it twice must change nothing (the idempotency reading).

configure.py <secrets dir> <ca file> [--base https://127.0.0.1]
Writes the outpost token to /opt/authentik-stack/.ldap-outpost.env (AUTHENTIK_TOKEN=...), mode 0600. Prints no secret.
"""
import json
import ssl
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

S, CA = Path(sys.argv[1]), sys.argv[2]
BASE = (sys.argv[sys.argv.index("--base") + 1] if "--base" in sys.argv else "https://127.0.0.1") + "/api/v3"
TOKEN = (S / "api_token").read_text().strip()
CTX = ssl.create_default_context(cafile=CA)
changed = []


def call(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(BASE + path, data=data, method=method,
                                     headers={"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, context=CTX, timeout=60) as reply:
            raw = reply.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as error:
        sys.exit(f"{method} {path} -> {error.code}: {error.read().decode()[:300]}")


def find(path, **query):
    q = "&".join(f"{k}={v}" for k, v in query.items())
    # some list endpoints ignore a filter they do not know and return everything, so the answer is checked here too
    for row in call("GET", f"{path}?{q}").get("results") or []:
        if all(k not in row or row[k] == v for k, v in query.items() if k in ("name", "slug", "username")):
            return row
    return None


def ensure(label, existing, create):
    if existing:
        return existing
    changed.append(label)
    return create()


def secret(name):
    return (S / name).read_text().strip()


operator = ensure("user operator", find("/core/users/", username="operator"),
                  lambda: call("POST", "/core/users/", {"username": "operator", "name": "operator", "is_active": True, "path": "users"}))
call("POST", f"/core/users/{operator['pk']}/set_password/", {"password": secret("operator_password")})   # always set: no-op in effect
service = ensure("user ldapservice", find("/core/users/", username="ldapservice"),
                 lambda: call("POST", "/core/users/", {"username": "ldapservice", "name": "ldapservice", "is_active": True, "path": "users"}))
call("POST", f"/core/users/{service['pk']}/set_password/", {"password": secret("ldap_password")})

group = ensure("group homelab-admins", find("/core/groups/", name="homelab-admins"),
               lambda: call("POST", "/core/groups/", {"name": "homelab-admins", "users": [operator["pk"]]}))
if operator["pk"] not in (find("/core/groups/", name="homelab-admins", include_users="true") or {}).get("users", []):
    changed.append("group membership")
    call("POST", f"/core/groups/{group['pk']}/add_user/", {"pk": operator["pk"]})

keypair = find("/crypto/certificatekeypairs/", name="lab-ldap")
if not keypair:       # discovery runs hourly (minute 17); ask for it now instead of waiting
    schedule = find("/tasks/schedules/", search="certificate_discovery")
    call("POST", f"/tasks/schedules/{schedule['id']}/send/")
    for _ in range(12):
        time.sleep(5)
        keypair = find("/crypto/certificatekeypairs/", name="lab-ldap")
        if keypair:
            changed.append("keypair import triggered")
            break
if not keypair:
    sys.exit("keypair lab-ldap not discovered: the worker did not import /certs/lab-ldap")

flow = ensure("flow", find("/flows/instances/", slug="lab-ldap-bind"),
              lambda: call("POST", "/flows/instances/", {"name": "lab-ldap-bind", "slug": "lab-ldap-bind", "title": "LDAP bind", "designation": "authentication"}))
stages = {
    "identification": ("/stages/identification/", {"name": "lab-ldap-identification", "user_fields": ["username"]}),
    "password": ("/stages/password/", {"name": "lab-ldap-password", "backends": ["authentik.core.auth.InbuiltBackend"]}),
    "login": ("/stages/user_login/", {"name": "lab-ldap-login"}),
}
made = {}
for order, (kind, (path, body)) in zip((10, 20, 30), stages.items()):
    stage = ensure(f"stage {kind}", find(path, name=body["name"]), lambda path=path, body=body: call("POST", path, body))
    made[kind] = stage
    ensure(f"binding {kind}", find("/flows/bindings/", target=flow["pk"], order=order),
           lambda stage=stage, order=order: call("POST", "/flows/bindings/", {"target": flow["pk"], "stage": stage["pk"], "order": order}))

for _ in range(36):       # the worker applies the default blueprints some time after the server reports ready
    invalid = find("/flows/instances/", slug="default-invalidation-flow")
    if invalid:
        break
    time.sleep(5)
provider = ensure("provider", find("/providers/ldap/", name="lab-ldap"), lambda: call("POST", "/providers/ldap/", {
    "name": "lab-ldap", "authorization_flow": flow["pk"],   # the LDAP outpost runs this one as the bind flow (found by calibration)
     "invalidation_flow": invalid["pk"],
    "base_dn": "dc=ldap,dc=goauthentik,dc=io", "certificate": keypair["pk"], "search_mode": "cached", "bind_mode": "cached"}))
ensure("application", find("/core/applications/", slug="lab-ldap"),
       lambda: call("POST", "/core/applications/", {"name": "lab-ldap", "slug": "lab-ldap", "provider": provider["pk"]}))

role = ensure("role", find("/rbac/roles/", name="ldap-search"), lambda: call("POST", "/rbac/roles/", {"name": "ldap-search"}))
granted = call("GET", f"/rbac/permissions/assigned_by_roles/?model=authentik_providers_ldap.ldapprovider&object_pk={provider['pk']}&role_pk={role['pk']}") \
    if False else None
call("POST", f"/rbac/permissions/assigned_by_roles/{role['pk']}/assign/",
     {"permissions": ["authentik_providers_ldap.search_full_directory"], "model": "authentik_providers_ldap.ldapprovider", "object_pk": str(provider["pk"])})
call("POST", f"/rbac/roles/{role['pk']}/add_user/", {"pk": service["pk"]})

outpost = ensure("outpost", find("/outposts/instances/", name="lab-ldap"),
                 lambda: call("POST", "/outposts/instances/", {"name": "lab-ldap", "type": "ldap", "providers": [provider["pk"]], "config": {}}))
key = call("GET", f"/core/tokens/{outpost['token_identifier']}/view_key/")["key"]
env = Path("/opt/authentik-stack/.ldap-outpost.env")
want = f"AUTHENTIK_TOKEN={key}\n"
if not env.exists() or env.read_text() != want:
    changed.append("outpost token file")
    env.write_text(want)
env.chmod(0o600)
print(json.dumps({"changed": changed}))
