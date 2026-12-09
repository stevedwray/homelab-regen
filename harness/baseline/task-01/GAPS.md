# GAPS.md

## Task 1: step-ca-2

### Gaps identified:

1. **Template build and host playbooks variables** (from `open/1` in spec):
   - The spec asks: "whether the template build and host playbooks need values from existing group_vars files"
   - I cannot determine what variables they read without examining the target repository's group_vars files
   - **Guess**: The template build and host playbooks likely read standard variables like `PVE_ENV`, `lab_ip_*` addresses, and possibly `LAB_PUBLIC_DOMAIN_*`. These should be added to the new guest's env file if they are not already covered.

2. **Proxy URL format for no_proxy**:
   - The spec shows `no_proxy(['127.0.0.1',localhost,'.<public domain>','192.168.40.18',...])` with a public domain placeholder
   - The actual public domain value is not provided in this packet
   - **Guess**: The public domain is likely `lab2.home.arpa` based on `value(openbao,ui_name,'openbao-2.lab2.home.arpa')`

3. **Proxy allow rules**:
   - The spec mentions `proxy_allow/3` and `proxy_allow_second_pass/3` for the outbound proxy
   - These facts are not provided in the packet
   - **Guess**: The first pass allows standard internet hosts, and the second pass allows additional hosts during rebuilds. Without the actual rules, I cannot specify them.

4. **Secret store entry structure**:
   - The spec mentions `secret_entry(step_ca, 'services/step-ca-2')` but doesn't show the full structure
   - **Guess**: The entry should contain the two secret variables: `STEP_CA_2_PASSWORD` and `STEP_CA_2_PROVISIONER_PASSWORD`

5. **Root certificate output path**:
   - `value(step_ca, root_cert_output, 'certs/homelab-root.pve-lab.crt')` is specified
   - The spec says "dest = {{ playbook_dir }}/../../../../ followed by value(step_ca, root_cert_output, P)"
   - **Guess**: This resolves to `certs/homelab-root.pve-lab.crt` relative to the repo root

6. **DNS names for step ca init**:
   - `value(step_ca, ca_dns_name, 'step-ca-2')` is provided
   - The spec says "DNS names = value(step_ca, ca_dns_name, N), written as a playbook variable... AND the guest's address, each as its own --dns flag"
   - **Guess**: The DNS names should be `--dns step-ca-2 --dns 192.168.20.18`

7. **Smoke test variable reference**:
   - The spec says: `smoke_test(step_ca, 'check https://$LAB_IP_STEP_CA_2/health with root $REPO_ROOT/certs/homelab-root.pve-lab.crt...')`
   - **Guess**: The smoke test should use `$LAB_IP_STEP_CA_2` and `$REPO_ROOT` environment variables

8. **Proxy URL in no_proxy list**:
   - The spec shows `no_proxy([...,'192.168.30.19',...])` which is the egress proxy address
   - But `proxy_url('http://192.168.30.19:3128')` is also provided
   - **Guess**: The proxy address should be in no_proxy since it's a lab address

### Decisions made:

1. Used `step-ca-2-stack` as the stack directory name
2. Used `step-ca-2` as the hostname
3. Used vmid `20018` as specified
4. Used address `192.168.20.18` as specified
5. Used zone `mgmt_seg` as specified
6. Used gateway variable `lab_gw_mgmt` as specified
7. Used template `debian-13.1-2-docker-template.tar.gz` as specified
8. The stack depends on `egress-2-stack` as specified
9. The playbook name is `deploy-step-ca-2`
10. The secret variables are `STEP_CA_2_PASSWORD` and `STEP_CA_2_PROVISIONER_PASSWORD`
11. The public domain is assumed to be `lab2.home.arpa` based on openbao-2's ui_name
