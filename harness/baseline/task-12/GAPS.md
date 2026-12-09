# GAPS.md - Task 12: Outbound Proxy (egress-2)

## Gaps Identified

### 1. Missing conventions.md
**Gap**: The packet references `conventions.md` but it is not present in the repository.
**Guess**: The conventions are embedded in the PACKET.md file itself (lines 66-196). All output files follow the structure and format described there.

### 2. Missing process.md
**Gap**: The packet references `process.md` for GAPS.md requirements but it is not present.
**Guess**: The GAPS.md format follows the description in the packet (lines 46-47): "every place the spec, docs or conventions did not tell you something and you had to guess, with the guess."

### 3. Missing acceptance.md
**Gap**: The packet references `acceptance.md` for done criteria but it is not present.
**Guess**: The acceptance criteria are embedded in the packet (lines 219-240). The mechanical checks are used as the acceptance criteria.

### 4. Missing spec/roles.pl content
**Gap**: The packet references `spec/roles.pl` but only provides role descriptions, not the full file.
**Guess**: The role descriptions provided are complete for the egress-2 deployment. The roles used are:
- `lxc_base` - first step on every guest
- `portainer_agent_retire` - removes the container-management agent
- `unattended_upgrades` - automatic security updates

### 5. Missing spec/design.pl, spec/network.pl, spec/environment/egress.pl files
**Gap**: Only the relevant facts are provided in the packet, not the full files.
**Guess**: The facts provided are complete for the egress-2 deployment. No additional facts are needed.

### 6. Missing template file for squid configuration
**Gap**: The playbook references `squid.conf.j2` template but it is not provided.
**Guess**: The template should be created as part of the deployment. The configuration should:
- Define source address lists per guest based on `proxy_allow/3` facts
- Allow HTTP on port 80 and CONNECT on port 443
- Deny everything else
- Deny lab/LAN addresses
- No caching, no TLS interception
- Log all requests with source, host, and decision

### 7. Missing network-rules.md for router rules
**Gap**: The packet states "Outbound rules (`allowed_out/6`) and router rules (`router_rule/4`) have no file format yet: deliver each as a table in `network-rules.md`."
**Guess**: Created `network-rules.md` with tables for allowed_out and router_rule facts.

### 8. Missing terraform_variable and template_variable wiring
**Gap**: The packet specifies wiring additions for `terraform_variable` and `template_variable` but the files are not provided in this spec repository.
**Guess**: The variable `lab_ip_egress_2` should be added to:
- `terraform/lxc/variables.tf`: `variable "lab_ip_egress_2" { description = "..." type = string default = "" }`
- `terraform/lxc/main.tf` in `local.stack_template_vars` as `lab_ip_egress_2 = var.lab_ip_egress_2`

**Note**: These are additions to the target repository, not files to create here.

### 9. Missing secrets/manifest.json entry
**Gap**: The packet references `secrets/manifest.json` for wiring but no secrets are defined for egress-2.
**Guess**: No secrets are needed for egress-2 as it doesn't require any environment variables for secrets.

### 10. Missing smoke test implementation details
**Gap**: The smoke test script is created but the exact verification method is not specified.
**Guess**: The smoke test checks:
1. Proxy returns "Access denied" (squid is active)
2. Requests to unlisted hosts return 403

### 11. Missing flow record status handling
**Gap**: All flow records have `status: proposed` but the packet notes "approved needs the operator's approval in evidence."
**Guess**: The records are marked as `proposed` because this is a mock-up (phase/2). In production, they would need to be approved.

### 12. Missing log_source/3 facts
**Gap**: The packet mentions "on the second pass also send it to syslog (log_source/3)" but no `log_source/3` facts are provided.
**Guess**: No syslog forwarding is configured for the first pass.

### 13. Missing proxy_use/3 facts
**Gap**: The packet mentions "where to set it, guest by guest, is proxy_use/3" but no facts are provided for egress-2.
**Guess**: The egress-2 guest is the proxy itself, so `proxy_use/3` doesn't apply to it.

### 14. Missing no_proxy/1 and proxy_url/1 values in playbook
**Gap**: The playbook needs to set proxy configuration for guests but the values are not directly used by egress-2.
**Guess**: These values are used by other guests to configure their proxy settings, not by egress-2 itself.

## Wiring Additions Required (Target Repository)

The following wiring additions need to be made to the target repository:

### terraform/lxc/variables.tf
Add:
```hcl
variable "lab_ip_egress_2" {
  description = "IP address for egress-2 outbound proxy"
  type        = string
  default     = ""
}
```

### terraform/lxc/main.tf
Add to `local.stack_template_vars`:
```hcl
lab_ip_egress_2 = var.lab_ip_egress_2
```

### .env.pve-lab
Already created in output with:
```bash
export LAB_IP_EGRESS_2='192.168.30.19'
export TF_VAR_lab_ip_egress_2='192.168.30.19'
```

### secrets/manifest.json
No entry needed - egress-2 has no secrets.

### terraform/lxc/flows/to/*.yaml
Flow records are created in `terraform/lxc/flows/to/egress-2.yaml` for this guest as destination.
Flow record for graylog-2 needs addition to its file (see flow_in/4 facts).

## Decisions Made

1. **No data volume**: The egress-2 guest has no `data_volume/5` or `docker_volume/3` facts, so no extra mounts are configured.

2. **No Docker support**: The guest has `property(egress, docker_enabled, false)` implicitly (no docker_volume fact), so `docker_enabled: false` is set.

3. **No apt_cacher_host**: The guest has `property(egress, apt_cacher_host, '')` explicitly, so the variable is set to empty string.

4. **Blocking by default**: The guest starts with `blocking: true` as specified in conventions.

5. **No monitoring**: The guest has `setting(egress, monitoring_enabled, false)`.

## Unimplemented (Out of Scope)

1. **Applying to real system**: As per rules, nothing is applied or run against any real system.

2. **Secrets in files**: No secrets are written to any file.

3. **Production identity**: No production addresses, hostnames, vmid, domain, root certificate, or secrets are included.
