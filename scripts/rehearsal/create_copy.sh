#!/usr/bin/env bash
# Build the EspoCRM upgrade rehearsal copy of Cleveland's production CRM
# (prds/espocrm-10-upgrade-plan.md § 8). Runs on Doug's desktop computer with
# doctl, in the context that holds production.
#
#   scripts/rehearsal/create_copy.sh <snapshot id> <your public IPv4>   # dry run
#   scripts/rehearsal/create_copy.sh <snapshot id> <your public IPv4> --apply
#
# 1. A firewall bound to the tag crm-rehearsal: inbound SSH and HTTPS from
#    the one address given, NO outbound rule at all (DigitalOcean then allows
#    no outbound traffic). Created before the droplet, so it applies from birth.
# 2. The droplet crm-rehearsal, from the snapshot, same size and region as
#    production, tagged crm-rehearsal, with first-boot.yaml as its user data
#    (Docker and the agent masked; container egress dropped).
# Nothing about production changes. Undo (phase 4):
#   doctl compute droplet delete crm-rehearsal --force
#   doctl compute firewall delete <firewall id> --force
set -euo pipefail
snap="${1:-}"; ip="${2:-}"; apply=0; [ "${3:-}" = "--apply" ] && apply=1
[ -n "$snap" ] && [[ "$ip" =~ ^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$ ]] \
  || { echo "usage: $0 <snapshot id> <public IPv4> [--apply]" >&2; exit 64; }
here="$(cd "$(dirname "$0")" && pwd)"
doctl compute snapshot get "$snap" --format Name --no-header >/dev/null \
  || { echo "STOP: no snapshot $snap"; exit 1; }
if doctl compute droplet list --format Name --no-header | grep -qx crm-rehearsal; then
  echo "STOP: a droplet named crm-rehearsal already exists"; exit 1
fi
echo "snapshot $(doctl compute snapshot get "$snap" --format Name --no-header)"
echo "firewall crm-rehearsal: inbound 22 and 443 from $ip only; no outbound"
echo "droplet  crm-rehearsal: s-2vcpu-4gb, nyc1, tag crm-rehearsal, user data first-boot.yaml"
[ "$apply" = 1 ] || { echo "DRY RUN: nothing created."; exit 0; }

doctl compute tag create crm-rehearsal >/dev/null 2>&1 || true
if ! doctl compute firewall list --format Name --no-header | grep -qx crm-rehearsal; then
  doctl compute firewall create --name crm-rehearsal --tag-names crm-rehearsal \
    --inbound-rules "protocol:tcp,ports:22,address:$ip/32 protocol:tcp,ports:443,address:$ip/32" \
    --format ID,Name,Status
fi
doctl compute droplet create crm-rehearsal --image "$snap" --size s-2vcpu-4gb --region nyc1 \
  --tag-name crm-rehearsal --ssh-keys 57178216 --user-data-file "$here/first-boot.yaml" \
  --wait --format ID,Name,PublicIPv4,Status
