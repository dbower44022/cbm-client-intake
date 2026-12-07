#!/usr/bin/env bash
# Delete the patch-test copy, its firewall, and the snapshots Server
# Administration took of it (names start sa-bma-patch-test). Doug's desktop
# computer, doctl context bma. Never touches the Association's own droplet.
#   scripts/patch-test/delete_copy.sh            # dry run
#   scripts/patch-test/delete_copy.sh --apply
set -euo pipefail
apply=0; [ "${1:-}" = "--apply" ] && apply=1
D="doctl --context bma"; NAME=bma-patch-test
did="$($D compute droplet list --format ID,Name --no-header | awk -v n="$NAME" '$2==n{print $1}')"
fid="$($D compute firewall list --format ID,Name --no-header | awk -v n="$NAME" '$2==n{print $1}')"
snaps="$($D compute snapshot list --format ID,Name --no-header | awk '$2 ~ /^sa-bma-patch-test/ {print $1" "$2}')"
[ "$did" != "617623165" ] || { echo "STOP: that is the Association's own droplet"; exit 1; }
echo "droplet:  ${did:-none}"; echo "firewall: ${fid:-none}"; echo "snapshots:"; echo "${snaps:-  none}"
[ "$apply" = 1 ] || { echo "DRY RUN: nothing deleted."; exit 0; }
[ -n "$did" ] && $D compute droplet delete "$did" --force
[ -n "$fid" ] && $D compute firewall delete "$fid" --force
[ -n "$snaps" ] && echo "$snaps" | while read -r id _; do $D compute snapshot delete "$id" --force; done
$D compute tag delete "$NAME" --force 2>/dev/null || true
echo "DELETED."
