#!/bin/bash
# Smoke test for egress-2 outbound proxy
# Exit non-zero on failure; requires a success result (not just a connection)

set -e

PROXY_HOST="${LAB_IP_EGRESS_2}"
PROXY_PORT="3128"

# Test 1: Check that squid is running
if ! curl -s --connect-timeout 5 "http://${PROXY_HOST}:${PROXY_PORT}" | grep -q "Access denied"; then
    echo "FAIL: Proxy is not active or not returning expected response"
    exit 1
fi

# Test 2: Verify that requests to unlisted hosts are refused (403)
# Using a test host that should not be in the allow list
UNLISTED_HOST="example-unlisted-host.test"
if curl -s -o /dev/null -w "%{http_code}" --proxy "http://${PROXY_HOST}:${PROXY_PORT}" "http://${UNLISTED_HOST}" | grep -q "403"; then
    echo "PASS: Unlisted host correctly refused with 403"
else
    echo "FAIL: Unlisted host was not refused with 403"
    exit 1
fi

echo "All smoke tests passed"
exit 0
