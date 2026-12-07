#!/usr/bin/env bash
# Upgrade a CRM already on EspoCRM 10's layout (persistent/ + ephemeral/) to a
# later EspoCRM 10 release, minor versions included (10.0 -> 10.1), which
# Server Administration's "Apply a CRM patch" refuses. Streamed by on_crm.sh.
#
#   scripts/on_crm.sh bma scripts/upgrade_espocrm10.sh 10.1.5-fpm            # dry run
#   scripts/on_crm.sh bma scripts/upgrade_espocrm10.sh 10.1.5-fpm --apply
#
# Written 12-06-26 from Cleveland production's upgrade
# (prds/espocrm-10-upgrade-plan.md §§ 10-12): every Docker command has its
# standard input closed (this script IS standard input); EspoCRM's cache is
# emptied and a one-off container must report "installed" before the real
# start, so the image migrates and never runs its install action. Take a
# snapshot first. Refuses Cleveland's production (use the plan's order there).
# Undo: put the old tag back in docker-compose.yml (backup
# docker-compose.yml.pre-<tag>) and start again; EspoCRM does not downgrade a
# migrated database, so after a migration the way back is the snapshot.
set -uo pipefail
tag="${1:-}"; apply=0; [ "${2:-}" = "--apply" ] && apply=1
fail() { echo "STOP: $*"; exit 1; }
ok() { echo "  ok  $*"; }
[[ "$tag" =~ ^10\.[0-9]+\.[0-9]+-fpm$ ]] || fail "give the new tag, such as 10.1.5-fpm"
[ "$(hostname)" = "cbm-espocrm-prod" ] && fail "this is Cleveland's production; not with this script"
cd /var/www/espocrm || fail "/var/www/espocrm not found"
E=data/espocrm
echo "== $( [ "$apply" = 1 ] && echo APPLY || echo 'DRY RUN') on $(hostname): EspoCRM to $tag"
[ -d "$E/persistent/data" ] || fail "not EspoCRM 10's layout (no $E/persistent/data)"
cur="$(grep -oE 'image:[[:space:]]*espocrm/espocrm:[^[:space:]]+' docker-compose.yml | head -1 | sed 's/.*://')"
echo "  current $cur, installed $(docker exec espocrm bin/command config:get version </dev/null 2>/dev/null)"
[ "$cur" != "$tag" ] || fail "already on $tag"
echo "  add-ons: $(docker exec -u www-data -w /var/www/html espocrm bin/command extension -l </dev/null 2>/dev/null | grep -E 'Name|Version' | tr -s ' ' | tr '\n' ' ')"
docker pull -q "espocrm/espocrm:$tag" </dev/null >/dev/null || fail "could not pull espocrm/espocrm:$tag"
ok "image espocrm/espocrm:$tag present"
[ "$apply" = 1 ] || { echo "DRY RUN: nothing changed."; exit 0; }

cp docker-compose.yml "docker-compose.yml.pre-$tag"
sed -i -E "s#(image:[[:space:]]*espocrm/espocrm:)[^[:space:]]+#\1$tag#" docker-compose.yml
docker compose config -q </dev/null || { cp "docker-compose.yml.pre-$tag" docker-compose.yml; fail "compose file does not parse; restored"; }
ok "compose: EspoCRM images now $tag"
timeout 120 docker compose stop espocrm-daemon espocrm-websocket espocrm </dev/null >/dev/null 2>&1
find "$E/persistent/data/cache" -mindepth 1 -delete 2>/dev/null
inst="$(timeout 180 docker compose run --rm --no-deps -T --entrypoint bin/command espocrm config:get isInstalled </dev/null 2>/dev/null | tr -d '\r' | tail -1)"
[ "$inst" = "true" ] || { cp "docker-compose.yml.pre-$tag" docker-compose.yml; timeout 180 docker compose up -d --no-deps espocrm espocrm-websocket espocrm-daemon </dev/null; fail "EspoCRM did not report installed ('$inst'); old tag restored and started"; }
ok "cache emptied; EspoCRM reports installed"
timeout 180 docker compose up -d --no-deps espocrm </dev/null >/dev/null 2>&1
state=""
for i in $(seq 1 90); do
  l="$(docker logs espocrm 2>&1)"
  echo "$l" | grep -q 'Running "install" action' && { state="INSTALL ACTION RAN"; break; }
  echo "$l" | grep -q "Migration failed" && { state="migration failed"; break; }
  echo "$l" | grep -q "ready to handle connections" && { state=ready; break; }
  sleep 5
done
docker logs espocrm 2>&1 | grep -vE '^\[.*NOTICE' | tail -12 | sed 's/^/  log: /'
[ "$state" = ready ] || fail "EspoCRM not ready ($state); the way back is the snapshot"
timeout 180 docker compose up -d --no-deps --force-recreate espocrm-websocket espocrm-daemon </dev/null >/dev/null 2>&1
# nginx keeps the CRM container's old network address after a recreate and
# answers 502 until restarted (the Association, 12-06-26).
docker restart espocrm-nginx </dev/null >/dev/null
sleep 8
docker ps --format '  {{.Names}}  {{.Image}}  {{.Status}}'
docker exec espocrm bin/command app-check </dev/null 2>&1 | sed 's/\x1b\[[0-9;]*m//g; s/^/  /'
echo "  version $(docker exec espocrm bin/command config:get version </dev/null)"
echo "APPLY FINISHED."
