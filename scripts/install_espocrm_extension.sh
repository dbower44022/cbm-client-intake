#!/usr/bin/env bash
# Install (or upgrade) an EspoCRM extension package on a CRM server, with
# EspoCRM's own command. Runs on Doug's desktop computer; copies the package
# over SSH.
#
#   scripts/install_espocrm_extension.sh rehearsal  <package.zip>
#   (a bare file name is looked up in ~/Dropbox/Projects/ClevelandBusinessMentors/ExtensionFiles/)
#   scripts/install_espocrm_extension.sh production <package.zip> --production
#
# Written 12-06-26 for prds/espocrm-10-upgrade-plan.md: EspoCRM 10 refuses
# Advanced Pack below 3.13.0, so 3.14.6 is installed on 9.3 before the
# upgrade (~/Dropbox/Projects/ClevelandBusinessMentors/ExtensionFiles/). An
# installed extension of the same name is upgraded in place, its data and
# licence kept. Production needs --production and a Server Administration
# snapshot first. Undo: the snapshot (EspoCRM does not downgrade extensions).
set -euo pipefail
target="${1:-}"; zip="${2:-}"; flag="${3:-}"
case "$target" in
  rehearsal)  host=root@198.199.69.54 ;;
  production) host=root@147.182.135.50
              [ "$flag" = "--production" ] || { echo "STOP: production needs --production (after a snapshot)"; exit 1; } ;;
  *) echo "usage: $0 <rehearsal|production> <package.zip> [--production]" >&2; exit 64 ;;
esac
# A bare file name is looked up in Cleveland's extension folder.
[ -r "$zip" ] || zip="$HOME/Dropbox/Projects/ClevelandBusinessMentors/ExtensionFiles/$zip"
[ -r "$zip" ] || { echo "STOP: no such file: $zip"; exit 1; }
m=$(unzip -l "$zip" | awk '/manifest.json/{print $4; exit}')
echo "package: $(unzip -p "$zip" "$m" | python3 -c 'import json,sys;d=json.load(sys.stdin);print(d["name"], d["version"], "for EspoCRM", d.get("acceptableVersions"))')"
name="$(basename "$zip")"
scp -q -o ConnectTimeout=20 "$zip" "$host:/root/$name"
ssh -o ConnectTimeout=20 "$host" bash -s -- "$name" <<'REMOTE'
set -euo pipefail
name="$1"
echo "on $(hostname):"
docker exec -u www-data -w /var/www/html espocrm php command.php extension -l 2>/dev/null | grep -A2 "Name: Advanced" | sed 's/^/  before: /' || true
docker cp "/root/$name" "espocrm:/tmp/$name"
docker exec -u root espocrm chown www-data:www-data "/tmp/$name"
docker exec -u www-data -w /var/www/html espocrm php command.php extension --file="/tmp/$name" 2>&1 | grep -vE '^(PHP )?(Deprecated|Warning|Notice)' | sed 's/^/  /'
docker exec -u root espocrm rm -f "/tmp/$name"
docker exec -u www-data -w /var/www/html espocrm php command.php extension -l 2>/dev/null | grep -A3 "Name: Advanced" | sed 's/^/  after: /' || true
REMOTE
