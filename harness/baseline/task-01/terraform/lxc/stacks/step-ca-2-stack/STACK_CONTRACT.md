# Stack Contract: step-ca-2

## Purpose

This guest runs a standalone Certificate Authority (CA) using step-ca, issuing TLS certificates to internal services via ACME (HTTP challenge). It is the second instance of the CA, built as a standalone server that builds its own certificate authority.

## Network

- **Zone**: mgmt_seg
- **IP Address**: `${lab_ip_step_ca_2}/24`
- **Gateway**: `${lab_gw_mgmt}`
- **DNS Server**: `${lab_gw_mgmt}`

## Inputs

- **Secrets** (read from environment at runtime):
  - `STEP_CA_2_PASSWORD`: Passphrase of the root and intermediate keys
  - `STEP_CA_2_PROVISIONER_PASSWORD`: Passphrase of the ACME provisioner

## Provides

- **step-ca-acme** (port 443, TCP): ACME HTTP challenge endpoint for certificate issuance

## Dependencies

- `egress-2-stack`: Must exist first (for outbound proxy access)

## Persistent State

- CA directory with keys, certificates, and configuration (`ca.json`)
- Root and intermediate keys (never leave the guest except for backup)
- The `ca.json` file is generated once on first build; regenerating it creates a new root CA and invalidates every certificate issued under the old one

## What Must Not Be Edited Casually

- `ca.json`: Regenerating it creates a new root CA
- Root and intermediate keys: These are the CA's identity
- The systemd unit configuration: Controls how step-ca runs

## Constraints

- Version-pinned binaries: step CLI and step-ca version 0.30.2
- No container workload: Native systemd service
- No Docker volumes: Not a container workload
- No package cache dependency: Built before the package cache exists (`apt_cacher_host: ""`)
