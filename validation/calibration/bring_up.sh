#!/bin/bash
# Run inside the validation guest. Brings up the calibration stack from nothing: certs, env, compose, health.
# usage: bring_up.sh <secrets dir>   (needs authentik_secret_key etc. as files; created here if absent)
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd); S=${1:?secrets dir}; D=/opt/authentik-stack
mkdir -p "$S" "$D"; chmod 700 "$S"
for n in secret_key db_password bootstrap_password api_token operator_password ldap_password; do
  [ -s "$S/$n" ] || { head -c 24 /dev/urandom | base64 | tr '+/' '-_' | tr -d '=\n' > "$S/$n"; chmod 600 "$S/$n"; }
done
cd "$D"
# The certificate is what the lxc_tls role leaves in /etc/lxc-tls (tls.crt, tls.key); the stack mounts that directory as it is.
if [ ! -s /etc/lxc-tls/tls.key ]; then          # standalone calibration only: the deployment's own role normally does this
  mkdir -p /etc/lxc-tls
  openssl req -x509 -newkey rsa:2048 -nodes -days 30 -subj "/CN=calibration synthetic root" -keyout root.key -out root.crt \
    -addext "basicConstraints=critical,CA:TRUE" -addext "keyUsage=critical,keyCertSign,cRLSign" 2>/dev/null
  openssl req -newkey rsa:2048 -nodes -subj "/CN=authentik.calibration" -keyout /etc/lxc-tls/tls.key -out srv.csr 2>/dev/null
  printf 'subjectAltName=DNS:localhost,IP:127.0.0.1,IP:10.99.0.2\nbasicConstraints=CA:FALSE\nkeyUsage=digitalSignature,keyEncipherment\nextendedKeyUsage=serverAuth\n' > san.cnf
  openssl x509 -req -in srv.csr -CA root.crt -CAkey root.key -CAcreateserial -days 30 -extfile san.cnf -out /etc/lxc-tls/tls.crt 2>/dev/null
  cat root.crt >> /etc/lxc-tls/tls.crt; chmod 644 /etc/lxc-tls/tls.crt; chgrp 1000 /etc/lxc-tls/tls.key; chmod 640 /etc/lxc-tls/tls.key
else
  cp /opt/validation-ca/root.crt root.crt
fi
umask 077
{
  echo "AUTHENTIK_SECRET_KEY=$(cat "$S/secret_key")"
  echo "AUTHENTIK_POSTGRES_PASSWORD=$(cat "$S/db_password")"
  echo "AUTHENTIK_BOOTSTRAP_PASSWORD=$(cat "$S/bootstrap_password")"
  echo "AUTHENTIK_BOOTSTRAP_TOKEN=$(cat "$S/api_token")"
} > .env
[ -e .ldap-outpost.env ] || : > .ldap-outpost.env
cp "$HERE/docker-compose.yml" docker-compose.yml; cp "$HERE/nginx.conf" nginx.conf
docker compose config -q
docker compose up -d postgresql redis server worker nginx
for i in $(seq 1 90); do
  curl -sf --cacert root.crt https://127.0.0.1/-/health/ready/ >/dev/null && { echo "ready after $((i*5))s"; exit 0; }
  sleep 5
done
echo "not ready"; docker compose ps; exit 1
