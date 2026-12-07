#!/usr/bin/env bash
# Move a CRM from EspoCRM 9.3's "legacy" Docker layout to EspoCRM 10's, and
# start the new EspoCRM. Streamed to the server by scripts/on_crm.sh.
#
#   scripts/on_crm.sh rehearsal  scripts/migrate_espocrm10_layout.sh 10.1.5-fpm            # dry run
#   scripts/on_crm.sh rehearsal  scripts/migrate_espocrm10_layout.sh 10.1.5-fpm --apply
#   scripts/on_crm.sh production scripts/migrate_espocrm10_layout.sh 10.1.5-fpm --apply --production
#   scripts/on_crm.sh rehearsal  scripts/migrate_espocrm10_layout.sh 10.1.5-fpm --undo   # back to 9.3
#
# Written 12-06-26 for prds/espocrm-10-upgrade-plan.md § 9. EspoCRM 10's
# images do not upgrade an installation that mounts the whole /var/www/html
# ("No further EspoCRM upgrades will be available"); they expect the layout
# Boston was built with on 10.0, copied here exactly:
#   data/espocrm/persistent/data          <- data/espocrm/data
#   data/espocrm/persistent/custom        <- data/espocrm/custom
#   data/espocrm/persistent/custom-client <- data/espocrm/client/custom
#   data/espocrm/ephemeral/client, ephemeral/public: refilled from the image
#     on every start; nginx reads them, and custom-client, read-only.
# The rest of the old folder (EspoCRM 9.3's program files) is kept, renamed
# data/espocrm-legacy-9.3, and nothing is deleted.
#
# --apply: stops nginx, the websocket, the daemon and the CRM (the database
# keeps running); moves the folders; rewrites the compose file's EspoCRM image
# tag and volume lines (backup docker-compose.yml.pre-v10); starts the CRM
# alone and waits while its entrypoint runs EspoCRM's "migrate" (the upgrade
# of the database and the add-ons) — up to 15 minutes; then starts the
# websocket and nginx, and the daemon (cron) on production only: the
# rehearsal copy keeps its cron stopped. Production needs --production, a
# Server Administration snapshot first, and pulls the image itself.
#
# Undo (before anything new is written to the CRM):
#   cd /var/www/espocrm && docker compose stop espocrm espocrm-daemon espocrm-websocket espocrm-nginx
#   mv data/espocrm/persistent/data data/espocrm-legacy-9.3/data
#   mv data/espocrm/persistent/custom data/espocrm-legacy-9.3/custom
#   mv data/espocrm/persistent/custom-client data/espocrm-legacy-9.3/client/custom
#   mv data/espocrm data/espocrm-v10-failed && mv data/espocrm-legacy-9.3 data/espocrm
#   cp docker-compose.yml.pre-v10 docker-compose.yml && docker compose up -d
# A failed "migrate" has already changed the database: then the way back is
# the snapshot.
set -uo pipefail
tag="${1:-}"; shift || true
apply=0; prod=0; undo=0
for a in "$@"; do case "$a" in --apply) apply=1 ;; --production) prod=1 ;; --undo) undo=1 ;; esac; done
fail() { echo "STOP: $*"; exit 1; }
ok() { echo "  ok  $*"; }
[[ "$tag" =~ ^10\.[0-9]+\.[0-9]+-fpm$ ]] || fail "give the new EspoCRM tag, such as 10.1.5-fpm"
host="$(hostname)"
if [ "$host" = "cbm-espocrm-prod" ] && [ "$prod" = 0 ]; then fail "this is Cleveland's production CRM; add --production (after a snapshot)"; fi
if [ "$host" != "cbm-espocrm-prod" ] && [ "$host" != "crm-rehearsal" ]; then fail "unexpected server $host"; fi
cd /var/www/espocrm || fail "/var/www/espocrm not found"
E=data/espocrm

if [ "$undo" = 1 ]; then
  # Back to the 9.3 legacy layout, as the header's undo lines. Only safe when
  # the migration stopped before changing the database (a "prepare" check).
  echo "== UNDO on $host: back to the legacy layout"
  [ -d data/espocrm-legacy-9.3 ] && [ -d "$E/persistent/data" ] && [ -f docker-compose.yml.pre-v10 ] \
    || fail "nothing to undo (no espocrm-legacy-9.3, persistent/data or docker-compose.yml.pre-v10)"
  docker compose stop espocrm espocrm-daemon espocrm-websocket espocrm-nginx >/dev/null 2>&1
  mv "$E/persistent/data" data/espocrm-legacy-9.3/data
  mv "$E/persistent/custom" data/espocrm-legacy-9.3/custom
  mv "$E/persistent/custom-client" data/espocrm-legacy-9.3/client/custom
  mv "$E" "data/espocrm-v10-failed-$(date +%Y%m%d-%H%M%S)"
  mv data/espocrm-legacy-9.3 "$E"
  cp docker-compose.yml.pre-v10 docker-compose.yml && rm docker-compose.yml.pre-v10
  ok "folders and compose file back as they were"
  if [ "$host" = "cbm-espocrm-prod" ]; then
    docker compose up -d --no-deps espocrm espocrm-websocket espocrm-daemon espocrm-nginx
  else
    docker compose up -d --no-deps espocrm espocrm-websocket espocrm-nginx
  fi
  sleep 15
  docker ps --format '  {{.Names}}  {{.Image}}  {{.Status}}'
  site="$(grep -oE "'siteUrl' => '[^']+'" "$E/data/config.php" | sed -E "s/.*'(https?:[^']+)'/\\1/")"
  echo "  $site/api/v1/App/user answers $(curl -sk -m 15 -o /dev/null -w '%{http_code}' "$site/api/v1/App/user") (401 = the CRM is up)"
  echo "UNDO finished."
  exit 0
fi
echo "== $( [ "$apply" = 1 ] && echo APPLY || echo 'DRY RUN') on $host: EspoCRM layout migration to $tag"

echo; echo "== 1. Checks"
grep -qE '^[[:space:]]*- \./data/espocrm:/var/www/html[[:space:]]*$' docker-compose.yml || fail "the compose file has no legacy mount; already migrated?"
ok "legacy mount present in the compose file"
for d in "$E/data" "$E/custom" "$E/client/custom"; do [ -d "$d" ] || fail "$d missing"; done
ok "data, custom and client/custom present ($(du -sh "$E/data" | cut -f1) of data)"
[ ! -e "$E/persistent" ] && [ ! -e data/espocrm-legacy-9.3 ] || fail "a previous migration left persistent/ or espocrm-legacy-9.3 behind"
ok "no earlier migration attempt on disk"
if docker image inspect "espocrm/espocrm:$tag" >/dev/null 2>&1; then
  ok "image espocrm/espocrm:$tag present"
elif [ "$host" = "crm-rehearsal" ]; then
  fail "image espocrm/espocrm:$tag is not on the copy; send it with scripts/rehearsal/ship_image.sh"
else
  [ "$apply" = 1 ] && { docker pull -q "espocrm/espocrm:$tag" >/dev/null || fail "could not pull espocrm/espocrm:$tag"; ok "image pulled"; } \
    || ok "image will be pulled"
fi
echo "  free on /: $(df -h / | awk 'NR==2{print $4}')"

[ "$apply" = 1 ] || { echo; echo "DRY RUN: nothing changed. Run again with --apply."; exit 0; }

echo; echo "== 2. Stop EspoCRM (the database keeps running)"
docker compose stop espocrm-nginx espocrm-websocket espocrm-daemon espocrm >/dev/null 2>&1
ok "stopped: $(docker ps --format '{{.Names}}' | tr '\n' ' ')running"

echo; echo "== 3. Move the folders"
cp -n docker-compose.yml docker-compose.yml.pre-v10 2>/dev/null || cp docker-compose.yml docker-compose.yml.pre-v10
mkdir -p data/espocrm-v10/persistent data/espocrm-v10/ephemeral/client data/espocrm-v10/ephemeral/public
mv "$E/data" data/espocrm-v10/persistent/data
mv "$E/custom" data/espocrm-v10/persistent/custom
mv "$E/client/custom" data/espocrm-v10/persistent/custom-client
mv "$E" data/espocrm-legacy-9.3
mv data/espocrm-v10 "$E"
chown 33:33 "$E" "$E/persistent" "$E/ephemeral" "$E/ephemeral/client" "$E/ephemeral/public" "$E/persistent/custom-client"
ok "moved; old program files kept as data/espocrm-legacy-9.3"

echo; echo "== 4. Rewrite the compose file"
TAG="$tag" python3 - <<'PY' || { echo "STOP: compose rewrite failed"; exit 1; }
import os, re
tag = os.environ["TAG"]
p = "docker-compose.yml"
lines = open(p, encoding="utf-8").read().split("\n")
out, svc = [], None
php = ["./data/espocrm/persistent/data:/var/www/html/data",
       "./data/espocrm/persistent/custom:/var/www/html/custom",
       "./data/espocrm/persistent/custom-client:/var/www/html/client/custom",
       "./data/espocrm/ephemeral/client:/var/www/html/client",
       "./data/espocrm/ephemeral/public:/var/www/html/public"]
web = ["./data/espocrm/ephemeral/client:/var/www/html/client:ro",
       "./data/espocrm/ephemeral/public:/var/www/html/public:ro",
       "./data/espocrm/persistent/custom-client:/var/www/html/client/custom:ro"]
n = 0
for l in lines:
    m = re.match(r"^  ([A-Za-z0-9_-]+):\s*$", l)
    if m: svc = m.group(1)
    m = re.match(r"^(\s*)- \./data/espocrm:/var/www/html\s*$", l)
    if m:
        ind = m.group(1)
        out += [f"{ind}- {v}" for v in (web if svc == "espocrm-nginx" else php)]
        n += 1
        continue
    out.append(re.sub(r"(image:\s*espocrm/espocrm:)\S+", r"\g<1>" + tag, l))
open(p, "w", encoding="utf-8").write("\n".join(out))
print(f"  ok  {n} legacy mounts replaced; EspoCRM images now {tag}")
PY
docker compose config -q || { cp docker-compose.yml.pre-v10 docker-compose.yml; fail "the new compose file does not parse; restored"; }

echo; echo "== 5. Start EspoCRM and let it migrate (up to 15 minutes)"
# EspoCRM 9.3's cache breaks 10.x's first "is it installed?" test, and the
# image then runs its INSTALL action on a live CRM (found on the rehearsal
# copy 12-06-26: scheduled jobs switched back on, the admin password reset
# from the compose file, and on a CRM with cron on it would have skipped the
# database migration). The cache is disposable: empty it, then prove the test
# says "true" with a one-off container before the real start.
find "$E/persistent/data/cache" -mindepth 1 -delete 2>/dev/null
ok "EspoCRM's cache emptied"
# </dev/null: this script arrives over SSH as standard input, and on
# production 12-06-26 "docker compose run" swallowed the rest of it, so the
# script ended here with EspoCRM stopped.
inst="$(docker compose run --rm --no-deps -T --entrypoint bin/command espocrm config:get isInstalled </dev/null 2>/dev/null | tr -d '\r' | tail -1)"
[ "$inst" = "true" ] || fail "EspoCRM 10 does not see this CRM as installed (got '$inst'); it would run its install action. Undo with --undo."
ok "EspoCRM 10 sees the CRM as installed, so it will migrate, not install"
docker compose up -d --no-deps espocrm </dev/null
deadline=$((SECONDS + 900)); state=""
while [ $SECONDS -lt $deadline ]; do
  if docker logs espocrm 2>&1 | grep -q 'Running "install" action'; then state="install action ran"; break; fi
  if docker logs espocrm 2>&1 | grep -q "Migration failed"; then state=failed; break; fi
  # Ready = migrated and the database answers; cron is judged separately,
  # because the rehearsal copy keeps it off on purpose.
  chk="$(docker exec espocrm bin/command app-check 2>&1 | sed 's/\x1b\[[0-9;]*m//g')"
  if echo "$chk" | grep -q "Migration not needed: OK" && echo "$chk" | grep -q "Database: OK"; then state=ready; break; fi
  sleep 10
done
echo "$chk" | sed 's/^/  app-check: /' 
docker logs espocrm 2>&1 | grep -E "^(info|warning|error):" | tail -15 | sed 's/^/  log: /'
[ "$state" = ready ] || fail "EspoCRM did not become ready ($state). The database may be part-migrated: the way back is the snapshot."
ok "EspoCRM ready: version $(docker exec espocrm bin/command config:get version 2>/dev/null)"

echo; echo "== 6. Start the rest"
if [ "$host" = "cbm-espocrm-prod" ]; then
  timeout 180 docker compose up -d --no-deps --force-recreate espocrm-websocket espocrm-daemon espocrm-nginx </dev/null
else
  timeout 180 docker compose up -d --no-deps --force-recreate espocrm-websocket espocrm-nginx </dev/null
  ok "rehearsal copy: the daemon (cron) stays stopped"
fi
sleep 5
docker ps --format '  {{.Names}}  {{.Image}}  {{.Status}}'
site="$(docker exec espocrm bin/command config:get siteUrl 2>/dev/null)"
echo "  $site/api/v1/App/user answers $(curl -sk -m 15 -o /dev/null -w '%{http_code}' "$site/api/v1/App/user") (401 = the CRM is up)"
echo "  $site/ answers $(curl -sk -m 15 -o /dev/null -w '%{http_code}' "$site/") (200 = the sign-in page)"
echo; echo "APPLY finished."
