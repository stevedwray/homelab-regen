#!/usr/bin/env python3
"""Independent acceptance tests for task 9's Authentik setup. Read-only: they ask questions and change nothing.

python3 validation/acceptance.py --base https://127.0.0.1 --token-file T --ca root.crt --out results.json \
        --ldap-url ldaps://127.0.0.1:6636 --operator-password-file P --service-password-file S [--expect expect.json]

Written before any candidate was run and not changed to suit one. A test that proves wrong is corrected for every
candidate and the correction reported. Each test returns pass, fail or blocked (it could not be asked, which says
something about the environment or an earlier failure, not about the candidate) with the evidence it saw. Secrets are
read from files and never put in the evidence.

What is asked (names come from the spec: operator, homelab-admins, lab-ldap, ldapservice):
  users           the operator and ldapservice exist and are active
  group           homelab-admins exists and holds the operator
  keypair         the keypair lab-ldap is the provider's certificate
  bind_flow       the provider's bind flow (its authorization_flow field: that is the one the LDAP outpost runs, found by calibration) has an identification, a password and a login stage, in that order (or identification and login, with the identification stage's password_stage set)
  provider        an LDAP provider exists with the spec's base DN
  application     an application points at the provider
  role            a role exists and ldapservice has it
  outpost         an outpost of type ldap serves the provider, and reports in
  token           the outpost's token can be read back
  ldap_operator   the operator binds over LDAP with the right password; a wrong one is refused with LDAP result 49 (invalid credentials),
                  and not by a refused connection, a TLS error or a timeout (evaluator version 2; version 1 accepted any non-zero exit)
  ldap_search     ldapservice binds and a subtree search returns the operator; the operator's own search does not return ldapservice
  no_extras       nothing was created that the task does not ask for
"""
import argparse
import json
import os
import re
import ssl
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

STAGES = ("ak-stage-identification", "ak-stage-password", "ak-stage-user-login")


class Api:
    def __init__(self, base: str, token: str, ca: str | None):
        self.base, self.token = base.rstrip("/") + "/api/v3", token
        self.ctx = ssl.create_default_context(cafile=ca) if ca else ssl.create_default_context()

    def get(self, path: str, **query) -> dict:
        url = f"{self.base}{path}" + (("?" + urllib.parse.urlencode(query)) if query else "")
        request = urllib.request.Request(url, headers={"Authorization": f"Bearer {self.token}", "Accept": "application/json"})
        with urllib.request.urlopen(request, context=self.ctx, timeout=30) as reply:
            return json.load(reply)

    def one(self, path: str, **query) -> dict | None:
        found = self.get(path, **query).get("results") or []
        return found[0] if found else None


EVALUATOR_VERSION = 2   # 1: any non-zero exit counted as a rejected password; 2: only LDAP result 49 (invalid credentials) does
INVALID_CREDENTIALS = 49


def ldap_run(url: str, bind_dn: str | None, password: str | None, base: str, ca: str | None) -> tuple[int, list[str], str]:
    """(exit code, uid values returned, stderr) of a subtree search through the ldapsearch program.
    ldapsearch exits with the LDAP result code: 0 success, 49 invalid credentials, 255 (-1) cannot contact the server,
    which is also what a TLS failure gives. A timeout raises subprocess.TimeoutExpired (the test is then blocked)."""
    argv = [os.environ.get("ACCEPTANCE_LDAPSEARCH", "ldapsearch"), "-LLL", "-x", "-H", url, "-b", base, "-s", "sub", "(objectClass=*)", "uid", "cn"]
    if bind_dn:
        argv[2:2] = ["-D", bind_dn, "-w", password or ""]
    env = {"PATH": "/usr/bin:/bin", **({"LDAPTLS_CACERT": ca} if ca else {})}
    run = subprocess.run(argv, capture_output=True, text=True, env=env, timeout=60)
    return run.returncode, re.findall(r"^(?:uid|cn): (.+)$", run.stdout, re.M), run.stderr


def ldap(url: str, bind_dn: str | None, password: str | None, base: str, ca: str | None) -> tuple[int, list[str]]:
    code, found, _stderr = ldap_run(url, bind_dn, password, base, ca)
    return code, found


def rejected_as_invalid_credentials(code: int, stderr: str) -> bool:
    """A wrong password counts as rejected only when the server says so: result 49. A refused connection, a TLS error and a
    timeout are not a rejection of anything."""
    return code == INVALID_CREDENTIALS and "invalid credentials" in stderr.lower()


def run_all(api: Api, cfg: dict) -> dict:
    results, seen = {}, {}

    def test(name):
        def decorate(fn):
            try:
                ok, evidence = fn()
                results[name] = {"result": "pass" if ok else "fail", "evidence": evidence}
            except urllib.error.HTTPError as error:
                results[name] = {"result": "blocked", "evidence": f"the API answered {error.code} to {error.url.split('/api/v3')[-1]}"}
            except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
                results[name] = {"result": "blocked", "evidence": f"{type(error).__name__}: {str(error)[:200]}"}
            return fn
        return decorate

    @test("users")
    def _():
        seen["operator"] = api.one("/core/users/", username=cfg["operator"])
        seen["service"] = api.one("/core/users/", username=cfg["service_user"])
        found = {n: bool(u and u.get("is_active")) for n, u in (("operator", seen["operator"]), ("service", seen["service"]))}
        return all(found.values()), found

    @test("group")
    def _():
        group = api.one("/core/groups/", name=cfg["group"], include_users="true")
        seen["group"] = group
        member = bool(group and seen.get("operator") and seen["operator"]["pk"] in (group.get("users") or []))
        return member, {"group_exists": bool(group), "operator_is_member": member}

    @test("provider")
    def _():
        providers = api.get("/providers/ldap/").get("results") or []
        seen["provider"] = providers[0] if len(providers) == 1 else None
        seen["providers"] = len(providers)
        p = seen["provider"]
        return bool(p and p["base_dn"] == cfg["base_dn"]), {"providers": len(providers), "base_dn": p and p["base_dn"]}

    @test("keypair")
    def _():
        pair = api.one("/crypto/certificatekeypairs/", name=cfg["keypair"])
        return bool(pair and seen.get("provider") and seen["provider"]["certificate"] == pair["pk"]), \
            {"keypair_exists": bool(pair), "is_providers_certificate": bool(pair and seen.get("provider") and seen["provider"]["certificate"] == pair["pk"])}

    @test("bind_flow")
    def _():
        flow_pk = seen["provider"]["authorization_flow"]
        bindings = sorted(api.get("/flows/bindings/", target=flow_pk).get("results") or [], key=lambda b: b["order"])
        kinds = [b["stage_obj"]["component"].removesuffix("-form") for b in bindings]   # the API names them ak-stage-password-form
        # Two designs are accepted: a separate password stage between identification and login, or the password
        # check embedded in the identification stage (its password_stage field set) with only identification and login.
        # The embedded form counts only with password_stage set; ldap_operator still demands that a wrong password fails.
        embedded = False
        if kinds == [STAGES[0], STAGES[2]]:
            embedded = bool(api.get(f"/stages/identification/{bindings[0]['stage']}/").get("password_stage"))
        return kinds == list(STAGES) or embedded, {"stages_in_order": kinds, "expected": list(STAGES), "embedded_password": embedded}

    @test("application")
    def _():
        apps = [a for a in api.get("/core/applications/").get("results") or [] if a.get("provider") == seen["provider"]["pk"]]
        return len(apps) == 1, {"applications_pointing_at_the_provider": len(apps)}

    @test("role")
    def _():
        user = api.one("/core/users/", username=cfg["service_user"], include_roles="true")
        roles = [r["name"] for r in (user or {}).get("roles_obj") or []]
        return bool(roles), {"roles_of_service_user": roles}

    @test("outpost")
    def _():
        outposts = [o for o in api.get("/outposts/instances/").get("results") or []
                    if o["type"] == "ldap" and seen["provider"]["pk"] in o["providers"]]
        seen["outpost"] = outposts[0] if len(outposts) == 1 else None
        if not seen["outpost"]:
            return False, {"ldap_outposts_serving_the_provider": len(outposts)}
        health = api.get(f"/outposts/instances/{seen['outpost']['pk']}/health/")
        return bool(health), {"reports": len(health), "versions": sorted({str(h.get("version")) for h in health})}

    @test("token")
    def _():
        key = api.get(f"/core/tokens/{seen['outpost']['token_identifier']}/view_key/")
        return bool(key.get("key")), {"key_returned": bool(key.get("key"))}      # the key itself is never recorded

    def bind_dn(user):
        return f"cn={user},ou=users,{cfg['base_dn']}"

    @test("ldap_operator")
    def _():
        good, _found, _err = ldap_run(cfg["ldap_url"], bind_dn(cfg["operator"]), cfg["operator_password"], cfg["base_dn"], cfg.get("ca"))
        bad, _x, bad_err = ldap_run(cfg["ldap_url"], bind_dn(cfg["operator"]), cfg["operator_password"] + "x", cfg["base_dn"], cfg.get("ca"))
        rejected = rejected_as_invalid_credentials(bad, bad_err)
        return good == 0 and rejected, {"right_password_exit": good, "wrong_password_exit": bad,
                                         "wrong_password_rejected_as_invalid_credentials": rejected}

    @test("ldap_search")
    def _():
        code, found = ldap(cfg["ldap_url"], bind_dn(cfg["service_user"]), cfg["service_password"], cfg["base_dn"], cfg.get("ca"))
        own_code, own = ldap(cfg["ldap_url"], bind_dn(cfg["operator"]), cfg["operator_password"], cfg["base_dn"], cfg.get("ca"))
        ok = code == 0 and cfg["operator"] in found and cfg["service_user"] not in own
        return ok, {"service_search_exit": code, "operator_found_by_service": cfg["operator"] in found,
                    "service_user_visible_to_operator": cfg["service_user"] in own, "entries_seen_by_service": len(found)}

    @test("no_extras")
    def _():
        counts = {"providers": seen.get("providers"), "outposts": len(api.get("/outposts/instances/").get("results") or [])}
        expected = cfg.get("expect", {})
        extra = {k: counts[k] for k in expected if k in counts and counts[k] != expected[k]}
        return not extra, {"counts": counts, "differences_from_expected": extra}

    return results


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--base", required=True)
    p.add_argument("--token-file", type=Path, required=True)
    p.add_argument("--ca")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--ldap-url", default="ldaps://127.0.0.1:6636")
    p.add_argument("--operator-password-file", type=Path, required=True)
    p.add_argument("--service-password-file", type=Path, required=True)
    p.add_argument("--expect", type=Path, help="JSON of object counts a clean run should leave")
    p.add_argument("--base-dn", default="dc=ldap,dc=goauthentik,dc=io")
    a = p.parse_args()
    cfg = {"operator": "operator", "service_user": "ldapservice", "group": "homelab-admins", "keypair": "lab-ldap",
           "base_dn": a.base_dn, "ldap_url": a.ldap_url, "ca": a.ca,
           "operator_password": a.operator_password_file.read_text().strip(),
           "service_password": a.service_password_file.read_text().strip(),
           "expect": json.loads(a.expect.read_text()) if a.expect else {}}
    results = run_all(Api(a.base, a.token_file.read_text().strip(), a.ca), cfg)
    a.out.write_text(json.dumps(results, indent=1))   # the evaluator version is recorded by guest_run in the run result, not here
    for name, r in results.items():
        print(f"{r['result']:8} {name}")
    return 0 if all(r["result"] == "pass" for r in results.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
