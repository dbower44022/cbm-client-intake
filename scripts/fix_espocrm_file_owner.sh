#!/usr/bin/env bash
# Find, and with --apply fix, EspoCRM files not owned by the web user
# (www-data, uid 33). Streamed to the server by scripts/on_crm.sh.
#
#   scripts/on_crm.sh rehearsal  scripts/fix_espocrm_file_owner.sh            # list only
#   scripts/on_crm.sh rehearsal  scripts/fix_espocrm_file_owner.sh --apply
#   scripts/on_crm.sh production scripts/fix_espocrm_file_owner.sh --apply --production
#
# Written 12-06-26 for prds/espocrm-10-upgrade-plan.md: upgrading Advanced
# Pack on the rehearsal copy stopped with "Permission denied to delete files"
# because some CRM files belong to root (files copied in by hand over SSH
# keep root as owner). EspoCRM's own Docker images give every file to
# www-data; this does the same for the EspoCRM folder only, never the
# database, nginx or certificate folders. Production needs --production.
# Undo: not needed — www-data is the owner EspoCRM expects.
set -uo pipefail
apply=0; prod=0
for a in "$@"; do case "$a" in --apply) apply=1 ;; --production) prod=1 ;; esac; done
host="$(hostname)"
if [ "$host" = "cbm-espocrm-prod" ] && [ "$apply" = 1 ] && [ "$prod" = 0 ]; then
  echo "STOP: this is Cleveland's production CRM; add --production."; exit 1
fi
E=/var/www/espocrm/data/espocrm
[ -d "$E" ] || { echo "STOP: $E not found"; exit 1; }
echo "== $( [ "$apply" = 1 ] && echo APPLY || echo 'LIST ONLY') on $host"
echo; echo "== Files and folders in $E not owned by www-data (33), by top folder"
find "$E" \( ! -uid 33 -o ! -gid 33 \) -printf '%P\n' 2>/dev/null | awk -F/ '{print ($2 == "" ? $1 : $1 "/" $2)}' | sort | uniq -c | sort -rn | head -30
total=$(find "$E" \( ! -uid 33 -o ! -gid 33 \) 2>/dev/null | wc -l)
echo "  total: $total"
echo "  owners seen: $(find "$E" \( ! -uid 33 -o ! -gid 33 \) -printf '%u:%g\n' 2>/dev/null | sort | uniq -c | tr -s ' ' | tr '\n' ' ')"
[ "$apply" = 1 ] || { echo; echo "LIST ONLY: nothing changed. Run again with --apply."; exit 0; }
chown -R 33:33 "$E"
echo; echo "  ok  every file under $E now belongs to www-data; left: $(find "$E" \( ! -uid 33 -o ! -gid 33 \) | wc -l)"
echo "APPLY finished."
