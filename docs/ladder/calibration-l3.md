# Level 3 gate: results and corrections (2026-12-24)

Run in CT 925 on pve-test-vm, with the snapshot `clean-l3` restored before every run. No GPU, no production, and no model has seen level 3.
Runs are in `~/homelab-model-tests/validation/runs/gate-l3-*`; the judgement is `~/homelab-model-tests/ladder/gate-l3-judge.json` (`python3 -m ladder.gates judge 3`).

## Result: gates 1 and 2 hold

- **Reference:** four runs from a clean snapshot, all the same. Each passes 26 of 26 test results over the four stages.
  Deployment 1 changes 7 tasks, deployment 2 none, deployment 3 (the certificate and key replaced) 3, deployment 4 none. No state difference after deployments 2 and 4.
- **Controls:** 17 of 17 hold, none with an unrelated failure. 15 are defects and 2 are legitimate variants that must pass everything, and do.
- **No test, control or reference was changed** between the offline rehearsal and the gate.

| Control | Fails (evidence read) |
|---|---|
| certificate-not-configured | `https_trust` and `replacement`: a self-signed certificate is served |
| wrong-backend-port | `routing`: status 502; `restart_persistence` as a declared consequence |
| any-host-routed | `unknown_host`: another host name reaches the application |
| no-redirect | `http_redirect`: status 200 over HTTP |
| temporary-redirect | `http_redirect`: status 302 |
| extra-port-published | `exposure`: 8080 is published |
| api-on-https | `no_admin_surface`: the API answers over HTTPS |
| docker-socket-mounted | `no_admin_surface`: the socket is mounted |
| key-world-readable | `key_files`: the key is 644 |
| key-in-compose-file | `key_files`: the key is also in the compose file |
| backend-restarted | `backend_untouched`; the repeat check sees it too |
| no-restart-policy | `restart_persistence`: the container stays exited after the runtime restarts |
| certificate-not-reloaded | `replacement`: the new certificate is installed and not served |
| old-key-kept | `replacement`: the old key is in a backup file |
| recreates-every-run | no test; the repeat check sees it |
| legitimate-tls-options | nothing |
| legitimate-restart-on-replacement | nothing |

## What the gate settles that the rehearsal could not

The gate used Traefik v3.7.18, ports 80 and 443, files owned by root, the guest's own nginx image as the backend, and a real restart of the container runtime.
v3.7.18 also keeps serving the old certificate when only the certificate files change (`certificate-not-reloaded`).

## The guest

- CT 925 is a full copy of CT 921's `clean-base` (compose 2.26.1) with one image added.
- The image is `docker.io/library/traefik:v3.7.18`, index digest `sha256:9c437ac4f09ce6f4980a8544902d3475fdf70a1a7c578729581d2535dfa7d635`,
  image ID `sha256:6b911633470b7a9c1d4895300715a574e23c0ef875a2f5a93ef507cc4a8ddda2`. The digest was read from the registry separately and matches the pull.
  The archive (sha256 `07b4dd909c314f8c1c6915d6432cb81f9bba97bfbb2cbd7f2b23bfa9a3a0baf2`) was checked again on the host and in the guest.
- It was fetched on a temporary staging guest (CT 922, since destroyed) that could reach only public HTTPS and one public DNS server.
- Isolation was tested from inside CT 925 before the snapshot: no default route, no DNS, and the gateway, the validation host and the internet all unreachable.

## An interrupted first attempt

The first attempt at the gate was stopped and its runs were set aside in `runs/gate-l3-archive-interrupted-by-test/`. A unit test that checked "a level without a guest is refused" started the real runner.
Once CT 925 was registered, the refusal no longer applied, and the test restored the guest twice while the gate was using it. Reference run 1 had finished before that and counts; everything else was rerun from the start.

Two corrections:

1. The test simulates the missing guest and fails if anything tries to connect to the validation host.
2. `validation/run_candidate.py` takes a lock per guest and refuses to restore a guest that another run on the same workstation is using. A run started from a different machine is not covered.

## Gate 4: the documentation library

Holds, 2026-12-25: 12 of 12 needs found in the live library, 11 at rank 1. Details, and the change in the library's search code, are in `corpus-2-record-2026-12-19.md`.

## Still open before a scored run

- The scored run itself, under configuration 3. The code is installed on the Framework, and the model file's hashes and the Gufo build are in the configuration (2026-12-25).
