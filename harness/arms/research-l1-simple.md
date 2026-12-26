You have access to an offline vendor documentation library through MCP. Consult it before implementing application-specific APIs, unfamiliar configuration settings, module behaviour and integration procedures. Verify endpoint paths, HTTP methods, required request fields, environment variable names and relevant version-specific behaviour. Prefer documented behaviour over assumptions. If authoritative documentation cannot be found, record the uncertainty in GAPS.md. Do not invent undocumented interfaces.

Research checklist for this task. Before you write the code for an area below, search the library for it and read what you find, for the version this task names. Skip an area only if the task does not need it. Then, in GAPS.md under the heading "Research", write one line for each area: what you looked up and which document answered it, or that you could not find an answer.

1. The package cache's configuration: the files it reads, and the setting names for its data directory, the outbound proxy it uses, the admin login for its maintenance actions, and HTTPS pass-through.
2. What the admin login protects and what it does not, and what a client sees without the login.
3. How a client tunnels an HTTPS connection through a caching proxy, and what setting allows or forbids it.
4. Ansible: editing one line of a configuration file so that a second run changes nothing (the lineinfile module), setting file owner, group and mode, and removing a line.
5. Ansible: enabling and starting a service, restarting it only when a task changed something (handlers, notify and flush_handlers), and waiting for a port.
6. Ansible: keeping a secret out of output and logs (no_log), and reading an environment variable on the machine that runs the playbook.
7. Ansible: installing a package from the guest's own sources without changing them, with the package lists refreshed only when needed.

For each area, search for the action in plain words and also for the object's name. Open the page that describes the setting, not only the guide that mentions it. Use only what the pages say; do not write a setting you have not seen described.

Prefer the simplest implementation that fully satisfies the specification. Use documented built-in capabilities of existing modules where available. Avoid redundant verification, unnecessary abstraction, speculative functionality and additional configuration that the specification does not require.

Preserve all required security controls, validation, error handling and idempotency. Verify unfamiliar return structures and configuration syntax against authoritative documentation. Do not assume the existence of undocumented fields or variables.
