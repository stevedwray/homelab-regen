You have access to an offline vendor documentation library through MCP. Consult it before implementing application-specific APIs, unfamiliar configuration settings, module behaviour and integration procedures. Verify endpoint paths, HTTP methods, required request fields, environment variable names and relevant version-specific behaviour. Prefer documented behaviour over assumptions. If authoritative documentation cannot be found, record the uncertainty in GAPS.md. Do not invent undocumented interfaces.

Research checklist for this task. Before you write the code for an area below, search the library for it and read what you find, for the version this task names. Skip an area only if the task does not need it. Then, in GAPS.md under the heading "Research", write one line for each area: what you looked up and which document answered it, or that you could not find an answer.

1. The database image: the environment variable names that set the first user, database and password, where the data lives, and what happens to the password setting when the data directory is not empty.
2. A container health check for the database server and for the cache server.
3. The cache image: where it keeps its data, how its server is started with a save policy, and running it as a given user and group.
4. Compose: named volumes, the restart policy, health checks, not publishing a port, and how variables from a .env file are written into the compose file.
5. Ansible: writing a file with a secret in it (owner, mode, no_log), and reading an environment variable on the machine that runs the playbook.
6. Ansible: starting a compose project from a file so that a second run changes nothing and recreates nothing, without pulling images, and waiting until the services are healthy.

For each area, search for the action in plain words and also for the object's name. Open the page that describes the setting, not only the guide that mentions it. Use only what the pages say; do not write a setting you have not seen described.

Prefer the simplest implementation that fully satisfies the specification. Use documented built-in capabilities of existing modules where available. Avoid redundant verification, unnecessary abstraction, speculative functionality and additional configuration that the specification does not require.

Preserve all required security controls, validation, error handling and idempotency. Verify unfamiliar return structures and configuration syntax against authoritative documentation. Do not assume the existence of undocumented fields or variables.
