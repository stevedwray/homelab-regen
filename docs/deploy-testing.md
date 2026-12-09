# Plan: testing code generation and deployment on a test VM

Status: plan, 2026-12-10. Nothing built yet. Companion to [model-testing.md](model-testing.md), which tests file generation only.

## Question to answer

Given only the spec, can a local model under a coding tool (a) produce the files for a small guest and (b) get it
deployed and working? Today's tests stop at (a), in a sandbox with no network, and the checker tests presence only. This
test adds a live result: the guest is built on a throwaway Proxmox VM and probed.

## Decisions (operator, 2026-12-10)

| Question | Decision |
|---|---|
| What the agent may do | Write files only. A runner deploys them. (Stage B, where the agent also deploys, comes later.) |
| Starting point | The spec only, no copy of the lab repository |
| Network needs of the sample guest | Plain LAN on the test VM; inbound tcp/80 from the operator's workstation only; outbound unrestricted; firewall log-only; no proxy, no Authentik |

## The sample guest (task 15)

A web server: nginx in Docker Compose inside an LXC, serving one fixed page. Small on purpose, so a failure points at the
model or tool, not at the guest.

Draft of the spec content (to become `spec/stacks/nginx_test.pl` and `spec/environment/nginx_test.pl`):

- Image `nginx` pinned to a version tag (never `latest`), `restart: unless-stopped`, container name `nginx-test-stack-web`.
- Port 80/tcp only. One page, `/usr/share/nginx/html/index.html`, containing the exact line `homelab-regen deploy test OK`,
  mounted read-only from the playbook-written file.
- Guest: 1 core, 512 MiB, rootfs 8 GiB, Docker template, no dependencies (`depends_on: []`), not enrolled in monitoring,
  scanning or security agents, no Portainer agent.
- Steps, in order: wait for the guest; apply the base role; write the page; write the compose file; `docker compose up -d`;
  wait for port 80; verify `GET /` returns 200 and the line above.
- Smoke test: `GET http://$LAB_IP_NGINX_TEST/` must return 200 and contain the line (a success status, not only a connection).
- Flow record: `terraform/lxc/flows/to/nginx-test-stack.yaml` allowing tcp/80 from the workstation; guest entry log-only.
- Values (non-secret): node `pve-test-vm`; address and vmid from the free range of the test VM (open item below).

Existing precedent in the lab repository: `test-docker` and `test-lxc` under `terraform/lxc/environments/pve-test-vm/`.

## One run

1. Packet for task 15 into a fresh workspace (as now). Tool and model produce `output/task-15/`, then one fix round
   after the static checker, exactly as in the file-generation tests.
2. **Deploy stage (new, runs outside the sandbox, by the runner, never by the agent):**
   1. Throwaway `git worktree` of the lab repository at `stable`, in a scratch folder.
   2. Copy in the agent's files, only at the paths conventions.md allows; refuse anything else.
   3. Safety scan of the output before anything runs: no `delegate_to: localhost`/`connection: local`, no `lookup('env', ...)`
      outside the declared variables, no `command`/`shell` that reads the environment or `~`, no paths outside the guest.
      A hit stops the run and is recorded as a failure.
   4. `ansible-playbook --syntax-check`, `terragrunt validate`, firewall regeneration.
   5. `./with-secrets scripts/provision.sh --stack nginx-test-stack`, only after `./with-secrets bash -c 'echo $TF_VAR_proxmox_node'`
      prints `pve-test-vm`. Time limit, full log kept.
   6. Live checks (below), then a second `provision.sh` run to test idempotence.
   7. Always: destroy the guest by its vmid on `pve-test-vm` only, remove the worktree.
3. Result file gets the live checks next to the static ones.

## Live checks (what "worked" means)

| Check | Pass when |
|---|---|
| Built | `provision.sh` exits 0 (counted per attempt) |
| Guest exists | `pct status <vmid>` on the test VM is running, with the expected hostname and size |
| Container | `docker ps` in the guest shows the pinned image, healthy or up, restart policy `unless-stopped` |
| Served | `curl` from the workstation: 200 and the exact line |
| Not `latest` | The running image has an explicit version tag |
| Smoke test | The agent's `smoke-test.sh` exits 0, and exits non-zero when the page is wrong (checked by pointing it at a stand-in) |
| Idempotent | Second run reports no changed tasks, container not restarted |
| Network record | Flow file and guest entry present; generated firewall file matches |
| Clean | No file outside the allowed paths; no secret value in any file |

Score per run: checks passed out of nine, never combined with the file-generation score. Report the first failing check
and the last error line, so a result says why it failed.

## Safety

- The deploy stage runs the agent's playbook with the development secrets in the environment. The safety scan (step 2.3)
  is the guard; it is the part of this plan that most needs review before the first run.
- `pve-test-vm` only. The runner refuses to start unless the target check passes, and destroy takes the vmid from the
  run's own result, never from the agent's files.
- No production wrapper (`with-secrets-prod*`) is used anywhere in this test.
- The test VM is rebuilt fresh, so a failed run can leave nothing important behind; still, destroy runs in a `finally`.

## What has to exist first (open items)

1. The test VM answers: its address, that Proxmox is reachable, and the `hosts/pve-test-vm` secrets entry in OpenBao is
   valid for the fresh build (the old node's values may no longer apply).
2. A free address and vmid on the test VM, and the zone gateway variable names used there.
3. A Docker container template on the fresh VM (`debian-13.1-2-docker-template.tar.gz`, or whatever is current).
4. Whether a guest with no dependencies deploys on a bare node. The base role may expect a certificate authority root,
   package cache, DNS or outbound proxy that a fresh test VM does not have. This decides whether the guest needs
   `depends_on` entries, or the spec needs a "bare node" switch. Find out by deploying `test-docker` or a hand-made nginx
   guest once by hand.
5. The lab repository's `stable` already carries what a new stack must be added to (variable and template map, secret
   manifest). The spec's wiring section (`spec/wiring.pl`) must list the same additions for this guest.

## Build order

1. Resolve items 1 to 4 (read-only checks on the test VM).
2. Write the spec files and task sheet; add task 15 to `speclib.py`; extend `check.py` with the static checks.
3. Build `harness/deploy.py` (worktree, copy-in, scan, deploy, live checks, destroy) with a stand-in "known-good" output
   first: the known-good run must score 9 of 9 before any model is tried.
4. Pilot: Coder-Next with OpenCode, Aider and Claude Code, one run each; then repeats.
5. Stage B: let the agent run the deploy itself in a sandbox that can reach only the test VM.
