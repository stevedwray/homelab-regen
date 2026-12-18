#!/bin/bash
# NOT RUN. Level 1 needs an offline package source on the validation guest. Two parts; each needs the operator's approval first.
#
# Part 1, on a TEMPORARY STAGING GUEST on pve-test-vm that has a network route (a clone of CT 921's clean-base, on an ordinary vnet, destroyed afterwards):
#     bash stage_l1_repo.sh build /root/offline-apt          # downloads apt-cacher-ng and every dependency this guest lacks, builds the index
#     tar -C /root -czf offline-apt.tgz offline-apt          # then copy offline-apt.tgz out and destroy the staging guest
# Part 2, on CT 921 (no network), then snapshot it as clean-l1:
#     bash stage_l1_repo.sh install /root/offline-apt.tgz
#     pct snapshot 921 clean-l1                              # from the pve-test-vm shell, with the container stopped or running
#
# What part 2 does to the guest: unpacks the repository to /opt/offline-apt; turns off every other apt source (the guest has no network, and an
# unreachable source would make `apt update` fail); adds the repository as the only source; runs apt update once; records the listening
# ports as the baseline the no_extras test compares against. It does NOT install apt-cacher-ng.
set -euo pipefail
case "${1:-}" in
  build)
    out=${2:?folder}; mkdir -p "$out"
    apt-get update -qq
    apt-get install -y --download-only --reinstall -o Dir::Cache::archives="$out" apt-cacher-ng dpkg-dev
    rm -f "$out"/lock; rm -rf "$out"/partial
    (cd "$out" && dpkg-scanpackages . /dev/null 2>/dev/null | gzip -9 > Packages.gz)
    ls "$out" | wc -l ;;
  install)
    tgz=${2:?offline-apt.tgz}
    tar -C /opt -xzf "$tgz" && [ -d /opt/offline-apt ] || mv /opt/offline-apt* /opt/offline-apt 2>/dev/null || true
    mkdir -p /etc/apt/sources.disabled
    for f in /etc/apt/sources.list /etc/apt/sources.list.d/*; do [ -e "$f" ] && mv "$f" /etc/apt/sources.disabled/; done
    echo 'deb [trusted=yes] file:/opt/offline-apt ./' > /etc/apt/sources.list.d/offline.list
    apt-get update -qq
    apt-cache policy apt-cacher-ng | grep -q Candidate: || { echo "apt-cacher-ng is not available from the offline source"; exit 1; }
    mkdir -p /var/lib/validation
    ss -Htln | awk '{print $4}' | sed 's/.*://' | sort -un > /var/lib/validation/baseline-ports.txt
    dpkg -s apt-cacher-ng >/dev/null 2>&1 && { echo "apt-cacher-ng is already installed: not a clean base"; exit 1; }
    echo "ready: snapshot this guest as clean-l1" ;;
  *) sed -n 1,16p "$0"; exit 2 ;;
esac
