#!/bin/bash
# Level 1 needs an offline package source on the validation guest. Run in two places (each step approved by the operator, 2026-12-18):
#   build    on a TEMPORARY STAGING GUEST (a clone of CT 921's clean-base on vmbr0 with an egress allow-list), destroyed afterwards.
#   install  on the offline guest, from the verified archive.
# Authenticity: apt-get update verifies every InRelease against the Debian archive keyring (apt refuses a bad signature); the build then verifies
# the signatures again with gpgv, downloads through apt (which checks each package's hash against the signed index), and checks every file's
# sha256 against the signed Packages index independently. The resulting repository is NOT signed: its SHA256SUMS and the evidence file travel with it
# and `install` re-checks every file against SHA256SUMS before using it.
set -euo pipefail
KEYRING=/usr/share/keyrings/debian-archive-keyring.gpg
case "${1:-}" in
  build)
    out=${2:?folder}; rm -rf "$out"; mkdir -p "$out/partial"
    ev="$out/EVIDENCE.txt"; : > "$ev"
    apt-get update 2>&1 | tee -a "$ev"
    for f in /var/lib/apt/lists/*InRelease; do
      gpgv --keyring "$KEYRING" --output /dev/null "$f" 2>&1 | tee -a "$ev" | grep -q "Good signature" || { echo "BAD SIGNATURE: $f"; exit 1; }
    done
    echo "release signatures verified: $(ls /var/lib/apt/lists/*InRelease | wc -l) files" | tee -a "$ev"
    apt-get install -y --download-only -o Dir::Cache::archives="$out" apt-cacher-ng 2>&1 | tail -15 | tee -a "$ev"
    rm -rf "$out/partial" "$out/lock"
    bad=0
    for deb in "$out"/*.deb; do
      pkg=$(dpkg-deb -f "$deb" Package); ver=$(dpkg-deb -f "$deb" Version); arch=$(dpkg-deb -f "$deb" Architecture)
      want=$(apt-cache show "$pkg:$arch=$ver" 2>/dev/null | awk '/^SHA256:/ {print $2; exit}')
      got=$(sha256sum "$deb" | awk '{print $1}')
      [ -n "$want" ] && [ "$want" = "$got" ] || { echo "MISMATCH $pkg $ver want=$want got=$got" | tee -a "$ev"; bad=1; }
    done
    [ $bad = 0 ] || exit 1
    echo "every package matches the signed Packages index: $(ls "$out"/*.deb | wc -l) files" | tee -a "$ev"
    (cd "$out" && sha256sum *.deb > SHA256SUMS && dpkg-scanpackages . /dev/null 2>/dev/null | gzip -9 > Packages.gz && ls -l | tail -n +2 | wc -l)
    du -sh "$out" | tee -a "$ev" ;;
  install)
    tgz=${2:?offline-apt.tgz}
    rm -rf /opt/offline-apt; tar -C /opt -xzf "$tgz"
    (cd /opt/offline-apt && sha256sum -c --quiet SHA256SUMS) || { echo "checksum mismatch: not installing"; exit 1; }
    mkdir -p /etc/apt/sources.disabled
    for f in /etc/apt/sources.list /etc/apt/sources.list.d/*; do [ -e "$f" ] && mv "$f" /etc/apt/sources.disabled/; done
    echo 'deb [trusted=yes] file:/opt/offline-apt ./' > /etc/apt/sources.list.d/offline.list
    apt-get update -qq
    apt-cache policy apt-cacher-ng | grep -q 'Candidate: [0-9]' || { echo "apt-cacher-ng is not available from the offline source"; exit 1; }
    dpkg -s apt-cacher-ng >/dev/null 2>&1 && { echo "apt-cacher-ng is already installed: not a clean base"; exit 1; }
    apt-get install -s apt-cacher-ng | tail -3
    mkdir -p /var/lib/validation
    ss -Htln | awk '{print $4}' | sed 's/.*://' | sort -un > /var/lib/validation/baseline-ports.txt
    echo "ready: snapshot this guest as clean-l1" ;;
  *) sed -n 1,10p "$0"; exit 2 ;;
esac
