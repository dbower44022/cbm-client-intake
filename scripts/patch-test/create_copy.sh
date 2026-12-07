#!/usr/bin/env bash
# Build the throwaway copy of the Business Mentors Association's CRM server
# on which Server Administration's Apply a CRM patch is proven (plan phase 8,
# stop 8.3; Doug's choice 12-06-26). Runs on Doug's desktop computer with
# doctl's context bma. The snapshot pre-espocrm-10.1.5-20261207 holds the
# CRM on EspoCRM 10.0.12, so the button can move it to 10.1.4 (a minor
# version) and then to 10.1.5 (a patch).
#
#   scripts/patch-test/create_copy.sh <your public IPv4>            # dry run
#   scripts/patch-test/create_copy.sh <your public IPv4> --apply
#
# 1. Firewall bma-patch-test, bound to the tag bma-patch-test and made before
#    the droplet: inbound SSH from the one address only; outbound HTTPS and
#    DNS only (image pulls, the agent's reports), so no mail port is open.
# 2. Droplet bma-patch-test from the snapshot, same size and region as the
#    Association's, with first-boot.yaml (the agent masked, container egress
#    dropped). Nothing about the Association's server changes.
# Undo: scripts/patch-test/delete_copy.sh --apply
set -euo pipefail
ip="${1:-}"; apply=0; [ "${2:-}" = "--apply" ] && apply=1
[[ "$ip" =~ ^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$ ]] || { echo "usage: $0 <public IPv4> [--apply]" >&2; exit 64; }
here="$(cd "$(dirname "$0")" && pwd)"
D="doctl --context bma"
NAME=bma-patch-test
SNAP=258245396   # pre-espocrm-10.1.5-20261207
KEY=60754416     # crm-bma (~/.ssh/crm-bma)
[ "$($D compute snapshot get $SNAP --format Name --no-header)" = "pre-espocrm-10.1.5-20261207" ] \
  || { echo "STOP: snapshot $SNAP is not pre-espocrm-10.1.5-20261207"; exit 1; }
$D compute droplet list --format Name --no-header | grep -qx "$NAME" && { echo "STOP: droplet $NAME exists"; exit 1; }
echo "snapshot $SNAP pre-espocrm-10.1.5-20261207"
echo "firewall $NAME: inbound 22 from $ip only; outbound 443/tcp, 53/tcp+udp only"
echo "droplet  $NAME: s-2vcpu-4gb, nyc3, tag $NAME, key crm-bma, user data first-boot.yaml"
[ "$apply" = 1 ] || { echo "DRY RUN: nothing created."; exit 0; }
$D compute tag create "$NAME" >/dev/null 2>&1 || true
if ! $D compute firewall list --format Name --no-header | grep -qx "$NAME"; then
  $D compute firewall create --name "$NAME" --tag-names "$NAME" \
    --inbound-rules "protocol:tcp,ports:22,address:$ip/32" \
    --outbound-rules "protocol:tcp,ports:443,address:0.0.0.0/0,address:::/0 protocol:tcp,ports:53,address:0.0.0.0/0,address:::/0 protocol:udp,ports:53,address:0.0.0.0/0,address:::/0" \
    --format ID,Name,Status
fi
$D compute droplet create "$NAME" --image $SNAP --size s-2vcpu-4gb --region nyc3 \
  --tag-name "$NAME" --ssh-keys $KEY --user-data-file "$here/first-boot.yaml" \
  --wait --format ID,Name,PublicIPv4,Status
