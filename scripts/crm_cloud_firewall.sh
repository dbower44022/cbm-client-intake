#!/usr/bin/env bash
# Put a DigitalOcean cloud firewall in front of one CRM droplet. Runs on Doug's
# desktop computer with doctl, in the doctl context that holds the droplet.
#
#   scripts/crm_cloud_firewall.sh cbm-espocrm-prod           # dry run
#   scripts/crm_cloud_firewall.sh cbm-espocrm-prod --apply   # create
#
# Written 12-06-26 for step 4 of Cleveland production's maintenance. Docker
# publishes ports around the server's own firewall (ufw), so a cloud firewall,
# which sits outside the droplet, is the only thing that closes a port Docker
# opens by mistake later. Inbound: SSH 22, HTTP 80, HTTPS 443 and ping, from
# anywhere. Outbound: everything (the Server Administration agent, mail,
# updates and image pulls all connect outward). Nothing else is changed.
#
# Undo: doctl compute firewall delete <id printed below> --force
set -euo pipefail
droplet="${1:-}"; apply=0; [ "${2:-}" = "--apply" ] && apply=1
[ -n "$droplet" ] || { echo "usage: $0 <droplet name> [--apply]" >&2; exit 64; }
id="$(doctl compute droplet list --format ID,Name --no-header | awk -v n="$droplet" '$2==n {print $1}')"
[ -n "$id" ] || { echo "STOP: no droplet named $droplet in doctl context $(doctl auth list | grep current)"; exit 1; }
name="crm-${droplet}"
if doctl compute firewall list --format Name --no-header | grep -qx "$name"; then
  echo "A firewall named $name already exists; nothing to do."; exit 0
fi
all="address:0.0.0.0/0,address:::/0"
in="protocol:tcp,ports:22,$all protocol:tcp,ports:80,$all protocol:tcp,ports:443,$all protocol:icmp,$all"
out="protocol:tcp,ports:all,$all protocol:udp,ports:all,$all protocol:icmp,$all"
echo "droplet $droplet ($id); firewall $name"
echo "inbound : tcp 22, 80, 443 and icmp, from anywhere"
echo "outbound: everything"
if [ "$apply" = 1 ]; then
  doctl compute firewall create --name "$name" --droplet-ids "$id" \
    --inbound-rules "$in" --outbound-rules "$out" --format ID,Name,Status,DropletIDs
else
  echo "DRY RUN: nothing created. Run again with --apply."
fi
