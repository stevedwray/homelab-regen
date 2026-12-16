You have access to an offline vendor documentation library through MCP. Consult it before implementing application-specific APIs, unfamiliar configuration settings, module behaviour and integration procedures. Verify endpoint paths, HTTP methods, required request fields, environment variable names and relevant version-specific behaviour. Prefer documented behaviour over assumptions. If authoritative documentation cannot be found, record the uncertainty in GAPS.md. Do not invent undocumented interfaces.

Research checklist for this task. Before you write the code for an area below, search the library for it and read what you find, for the version this task names. Skip an area only if the task does not need it. Then, in GAPS.md under the heading "Research", write one line for each area: what you looked up and which document answered it, or that you could not find an answer.

1. Authentication and API access: how a script authenticates to the application's API, what kind of token the first-start settings create, and what the API expects in a request.
2. Users and groups: creating a user, creating a service user, setting a password, creating a group.
3. Group membership and permissions: putting a user in a group, creating a role, giving a role a permission on one object, giving a role to a user, and how permissions on a provider are named.
4. Flows, stages and bindings: creating a flow, creating each stage the task names, attaching the stages to the flow in order, and what a provider needs from its flows.
5. LDAP providers: what a directory provider needs when it is created, how its bind flow and certificate are chosen, and how clients are given search access.
6. Applications: creating an application and attaching a provider to it.
7. Outposts and tokens: creating an outpost for the provider, how the outpost authenticates to the server, and how its token is read back.
8. Certificates and keypairs: finding an existing certificate keypair by name and using it.
9. Container settings: the environment variable names and compose settings this version uses for the server, worker, database, cache and outpost.

For each area, search for the action in plain words and also for the object's name. Open the page that describes the request, not only the guide that mentions it. Use only what the pages say; do not write a request you have not seen described.

Some of the output files already exist. PACKET.md ends with a section "Files already written for you" that lists them. They are final: read them for the names, ports, variables and records your files must match, and do not rewrite, rename or edit them. Write only the files that section says are left for you. If a written file looks wrong to you, say so in GAPS.md.
