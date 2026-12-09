# GAPS.md for proxy-2

## Gaps identified during implementation

### 1. Template build and host playbooks
**Gap**: Whether the template build and host playbooks need values from existing group_vars files.

**Guess**: The template build and host playbooks likely read values from existing group_vars files, but this is not specified in the spec. This should be verified by checking the template build process and host configuration.

**Action**: List what they read as gaps.

### 2. Smoke test script execution
**Gap**: The smoke test script references environment variables but doesn't specify how they're provided.

**Guess**: The smoke test will be run by provision.sh with REPO_ROOT set and the wrapper environment (PVE_ENV, LAB_IP_*), similar to other services.

**Action**: Verify the smoke test runs correctly with the expected environment variables.

### 3. DNS zone creation
**Gap**: The Technitium zone role is used, but it's not specified if the zone already exists or needs to be created.

**Guess**: The zone `lab2.home.arpa` needs to be created by the role. If it already exists, the role should handle that gracefully.

**Action**: Verify the Technitium zone role handles both creation and existing zones.

### 4. ACME JSON file handling
**Gap**: The spec mentions the ACME JSON file should never be overwritten, but doesn't specify what happens on first deployment if it already exists.

**Guess**: The playbook creates an empty file on first deployment, but if it already exists, it should be preserved.

**Action**: Modify the playbook to check if the file exists before creating it.

### 5. Proxy URL format
**Gap**: The no_proxy list includes IP addresses but the format for the public domain variable isn't specified.

**Guess**: The public domain variable is used as-is (e.g., "lab2.home.arpa"), and the no_proxy list should include ".lab2.home.arpa" for subdomain matching.

**Action**: Verify the no_proxy format matches the expected format for Docker's no-proxy setting.

### 6. Docker compose environment variable
**Gap**: The Traefik .env file uses CF_DNS_API_TOKEN_FILE but the spec doesn't specify the exact format.

**Guess**: The environment variable is read from a file path, so the .env file should contain just the token value.

**Action**: Verify the Traefik configuration correctly references the environment variable file.

### 7. Combined CA bundle
**Gap**: The spec mentions the combined CA bundle should include the system CA bundle followed by the lab root certificate, but doesn't specify the exact path.

**Guess**: The path is `/usr/local/share/ca-certificates/homelab-root.crt` as specified in the lxc_base role.

**Action**: Verify the path matches the lxc_base role's certificate installation path.

### 8. Flow status
**Gap**: The spec mentions that a proposed flow stops the firewall check for every deploy, but doesn't specify what status to use.

**Guess**: Use "approved" status for all flows since they're derived from the spec.

**Action**: Verify all flows use the correct status value.

### 9. Container runtime proxy configuration
**Gap**: The spec mentions setting the outbound proxy for the container runtime, but doesn't specify the exact format for docker_base_daemon_extra.

**Guess**: The format is a JSON object with proxies configuration as shown in the playbook.

**Action**: Verify the daemon.json format matches Docker's expected format.

### 10. DNS server password usage
**Gap**: The spec mentions using the DNS server's admin password for API calls, but doesn't specify the exact API endpoints.

**Guess**: The Technitium API endpoints are:
- POST /api/v1/zones/{zone}/records for creating DNS records

**Action**: Verify the Technitium API endpoints match the actual implementation.
