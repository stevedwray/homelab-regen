#!/bin/bash
# Smoke test for step-ca-2
# Run by provision.sh with REPO_ROOT set and the wrapper environment (PVE_ENV, LAB_IP_*)
# No other variables are provided

set -e

# Variables provided by environment
# - REPO_ROOT: path to repository root
# - PVE_ENV: environment name (e.g., pve-lab)
# - LAB_IP_STEP_CA_2: IP address of step-ca-2

ROOT_CERT="${REPO_ROOT}/certs/homelab-root.${PVE_ENV}.crt"
HEALTH_URL="https://${LAB_IP_STEP_CA_2}/health"

# Check if root certificate exists
if [ ! -f "$ROOT_CERT" ]; then
    echo "FAIL: Root certificate not found at $ROOT_CERT"
    exit 1
fi

# Test health endpoint with the root certificate
# Require a healthy answer, not just a connection
response=$(curl --cacert "$ROOT_CERT" --silent --show-error --write-out "%{http_code}" --output /dev/null "$HEALTH_URL" 2>&1)

if [ "$response" != "200" ]; then
    echo "FAIL: Health check returned HTTP $response (expected 200)"
    exit 1
fi

echo "PASS: step-ca-2 health check successful"
exit 0
