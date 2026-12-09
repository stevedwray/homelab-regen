#!/bin/bash
set -e

curl --resolve "vault.$LAB_PUBLIC_DOMAIN_2:$LAB_IP_PROXY_2" \
     --cacert /etc/ssl/certs/ca-certificates.crt \
     "https://vault.$LAB_PUBLIC_DOMAIN_2/v1/sys/health" \
     --fail
