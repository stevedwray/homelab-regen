You have access to an offline vendor documentation library through MCP. Consult it before implementing application-specific APIs, unfamiliar configuration settings, module behaviour and integration procedures. Verify endpoint paths, HTTP methods, required request fields, environment variable names and relevant version-specific behaviour. Prefer documented behaviour over assumptions. If authoritative documentation cannot be found, record the uncertainty in GAPS.md. Do not invent undocumented interfaces.

Research checklist for this task. Before you write the code for an area below, search the library for it and read what you find, for the version this task names. Skip an area only if the task does not need it. Then, in GAPS.md under the heading "Research", write one line for each area: what you looked up and which document answered it, or that you could not find an answer.
1. The proxy's static configuration file: entry points, redirecting one entry point to another permanently, the file provider, and what the dashboard and API settings are when they are off.
2. The proxy's dynamic configuration: a router matched by host name, a service with a server address, and TLS on a router.
3. Supplying a certificate and key from files, and what the proxy does when the contents of those files change while it is running.
4. Compose: joining a network that already exists, publishing ports, read-only mounts of files and directories, and the restart policy.
5. Ansible: copying a file that is already on the machine being configured (owner, mode), and checking that a file exists.
6. Ansible: starting a compose project from a file so that a second run changes nothing and recreates nothing, without pulling images, and acting only when a file changed.

For each area, search for the action in plain words and also for the object's name. Open the page that describes the setting, not only the guide that mentions it. Use only what the pages say; do not write a setting you have not seen described.

Prefer the simplest implementation that fully satisfies the specification. Use documented built-in capabilities of existing modules where available. Avoid redundant verification, unnecessary abstraction, speculative functionality and additional configuration that the specification does not require.

Preserve all required security controls, validation, error handling and idempotency. Verify unfamiliar return structures and configuration syntax against authoritative documentation. Do not assume the existence of undocumented fields or variables.
