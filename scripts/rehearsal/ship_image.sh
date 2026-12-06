#!/usr/bin/env bash
# Carry a Docker image from Doug's desktop computer to the rehearsal copy over
# SSH, because the copy has no outbound internet at all
# (prds/espocrm-10-upgrade-plan.md § 8). Runs on Doug's desktop computer.
#
#   scripts/rehearsal/ship_image.sh espocrm/espocrm:10.1.5-fpm
#
# Pulls the image here if it is missing, streams it compressed to
# root@198.199.69.54 and loads it into Docker there. Changes nothing but the
# copy's image list. A few minutes for an image of about 700 MB.
set -euo pipefail
img="${1:-}"; [ -n "$img" ] || { echo "usage: $0 <image:tag>" >&2; exit 64; }
copy=root@198.199.69.54
docker image inspect "$img" >/dev/null 2>&1 || docker pull "$img"
echo "Sending $img ($(docker image inspect -f '{{.Size}}' "$img" | awk '{printf "%.0f MB", $1/1e6}')) to the rehearsal copy ..."
docker save "$img" | gzip -1 | ssh -o ConnectTimeout=20 "$copy" 'gunzip | docker load'
ssh -o ConnectTimeout=20 "$copy" "docker image inspect -f 'on the copy: {{index .RepoTags 0}} {{.Id}}' '$img'"
