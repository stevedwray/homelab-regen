"""Can the documentation library answer what task 9's steps 9 and 10 need? No model is involved.

python3 harness/retrieval_task09.py <server url> <results.json> [--ca FILE]

For each need: one search limited to its component and one unlimited, 8 results each. The rank is the first result
whose heading or text matches the marker; 0 means none did. A match says the passage is there, not that it is enough.
"""
import json
import re
import sys
import time

import docsproxy

# (need, component, query, marker)
NEEDS = [
 ("API authentication", "authentik", "authenticate to the authentik API with a bearer token", r"Bearer"),
 ("bootstrap token", "authentik", "create the admin API token automatically on first start", r"AUTHENTIK_BOOTSTRAP_TOKEN"),
 ("create user by API", "authentik", "API endpoint to create a user", r"/api/v3/core/users/"),
 ("set password by API", "authentik", "API endpoint to set a user's password", r"set_password"),
 ("group membership by API", "authentik", "API endpoint to add a user to a group", r"add_user|/api/v3/core/groups"),
 ("LDAP provider fields", "authentik", "create an LDAP provider through the API, required fields", r"authorization_flow|/api/v3/providers/ldap"),
 ("LDAP provider concept", "authentik", "create an LDAP provider", r"(?i)ldap provider"),
 ("bind flow stages", "authentik", "LDAP bind flow with identification, password and user login stages", r"(?is)identification.*password|password.*identification"),
 ("flow bindings by API", "authentik", "API to bind a stage to a flow", r"/api/v3/flows/bindings|FlowStageBinding"),
 ("service account", "authentik", "service account for LDAP bind", r"(?i)service account"),
 ("search permission", "authentik", "allow a service account to search the full LDAP directory", r"Search full LDAP directory|search_full_directory"),
 ("outpost create", "authentik", "create an LDAP outpost", r"(?i)ldap.*outpost|outpost.*ldap"),
 ("outpost token", "authentik", "get the token of an outpost for a manual deployment", r"ak-outpost-|AUTHENTIK_TOKEN"),
 ("outpost variables", "authentik", "environment variables of a manually deployed LDAP outpost container", r"AUTHENTIK_HOST"),
 ("update check setting", "authentik", "disable the update check", r"AUTHENTIK_DISABLE_UPDATE_CHECK"),
 ("role environment", "ansible-core", "set environment variables such as a proxy for all tasks in a role", r"environment:"),
 ("include_role apply", "ansible-core", "apply keywords such as environment to the tasks of include_role", r"(?s)apply:"),
 ("execution order", "ansible-core", "order in which pre_tasks, roles, tasks and post_tasks run", r"(?s)pre_tasks.*post_tasks|post_tasks.*pre_tasks"),
 ("outpost by API", "authentik", "API endpoint to create an outpost and its required fields", r"POST /api/v3/outposts/instances/"),
 ("outpost token by API", "authentik", "API endpoint that returns the key of a token", r"tokens/\{identifier\}/view_key"),
 ("role permission by API", "authentik", "API endpoint to assign a permission to a role", r"assigned_by_roles/\{uuid\}/assign"),
 ("application by API", "authentik", "API endpoint to create an application with a provider", r"POST /api/v3/core/applications/"),
]


def search(upstream, query: str, component: str | None) -> tuple[list, float]:
    arguments = {"query": query, "k": docsproxy.MAX_K, **({"component": component} if component else {})}
    started = time.monotonic()
    result = upstream.request("tools/call", {"name": "search_vendor_docs", "arguments": arguments})
    text = "\n".join(part.get("text", "") for part in result.get("content") or [])
    return [o for o in docsproxy.objects(text) if "file_path" in o], time.monotonic() - started


def main() -> int:
    ca = sys.argv[sys.argv.index("--ca") + 1] if "--ca" in sys.argv else None
    upstream = docsproxy.Upstream(sys.argv[1], ca)
    rows = []
    for need, component, query, marker in NEEDS:
        row = {"need": need, "query": query, "component": component, "marker": marker}
        for label, scope in (("limited", component), ("unlimited", None)):
            hits, seconds = search(upstream, query, scope)
            rank = next((n for n, h in enumerate(hits, 1)
                         if re.search(marker, f"{h.get('heading_path')}\n{h.get('chunk_text')}")), 0)
            row[label] = {"rank": rank, "results": len(hits), "seconds": round(seconds, 2),
                          "tokens_estimate": sum(len(h.get("chunk_text", "")) for h in hits) // 4,
                          "files": [h["file_path"] for h in hits]}
        rows.append(row)
        print(f"{need:26} limited: rank {row['limited']['rank'] or '-'} of {row['limited']['results']}, "
              f"~{row['limited']['tokens_estimate']} tok | unlimited: rank {row['unlimited']['rank'] or '-'}")
    with open(sys.argv[2], "w") as out:
        json.dump(rows, out, indent=1)
    for label in ("limited", "unlimited"):
        print(f"{label}: found for {sum(bool(r[label]['rank']) for r in rows)} of {len(rows)} needs")
    return 0


if __name__ == "__main__":
    sys.exit(main())
