#!/usr/bin/env bash
# Read, and change nothing: how a CRM server mounts EspoCRM's folders, and
# which EspoCRM version is really installed. Streamed by scripts/on_crm.sh.
#
#   scripts/on_crm.sh rehearsal scripts/read_espocrm_layout.sh
#   scripts/on_crm.sh boston    scripts/read_espocrm_layout.sh
#
# Written 12-06-26 for prds/espocrm-10-upgrade-plan.md: EspoCRM 10's Docker
# images refuse to upgrade a "legacy" installation, one that mounts the whole
# of /var/www/html, and expect data, custom, client and public as separate
# mounts. Boston was built on EspoCRM 10, so its layout is the working example
# for Cleveland's migration. Prints the compose file's service names with
# their image and volume lines only (no environment, no passwords), nginx's
# configuration (paths and server names), every
# container's mounts, the installed version and whether the CRM container is
# legacy by EspoCRM's own test.
set -uo pipefail
cd /var/www/espocrm 2>/dev/null || { echo "STOP: /var/www/espocrm not found"; exit 1; }

echo "== 1. Compose file: services, images, volumes, entrypoints"
awk '
  /^[[:space:]]*environment:/ {skip=1; next}
  /^  [a-zA-Z0-9_-]+:[[:space:]]*$/ {skip=0; print; next}
  /^    [a-z_]+:/ {skip=0}
  skip {next}
  /image:|volumes:|volumes_from:|entrypoint:|command:|^      - \.|^      - [a-z-]+:\/|working_dir:/ {print}
' docker-compose.yml

echo; echo "== 2. Every container's mounts"
for c in $(docker ps -a --format '{{.Names}}'); do
  echo "-- $c ($(docker inspect -f '{{.Config.Image}} {{.State.Status}}' "$c"))"
  docker inspect -f '{{range .Mounts}}   {{.Source}} -> {{.Destination}}{{println}}{{end}}' "$c" | grep -v '^$'
done

echo; echo "== 3. Installed EspoCRM version and layout"
for f in data/espocrm/data/config.php data/espocrm/data/data/config.php; do
  [ -r "$f" ] && echo "$f: $(grep -oE "'version'[[:space:]]*=>[[:space:]]*'[^']+'" "$f" | head -1)"
done
docker exec espocrm sh -c 'awk '"'"'$2 == "/var/www/html" {f=1} END {print (f ? "legacy layout (whole /var/www/html mounted)" : "new layout (separate mounts)")}'"'"' /proc/mounts'
docker exec espocrm sh -c 'cd /var/www/html && (bin/command config:get version 2>/dev/null || php command.php config:get version 2>/dev/null || echo "config:get not available")' | head -2
echo; echo "== 4. nginx configuration (server names and paths; no keys)"
for f in data/nginx/conf.d/default.conf.template data/nginx/espocrm.conf; do
  [ -r "$f" ] || { echo "-- $f: absent"; continue; }
  echo "-- $f ($(md5sum < "$f" | cut -c1-12))"
  grep -vE '^[[:space:]]*(#|$)' "$f" | grep -vE 'ssl_(certificate_key|password|session_ticket_key)'
done
echo; echo "Read only: nothing was changed."
