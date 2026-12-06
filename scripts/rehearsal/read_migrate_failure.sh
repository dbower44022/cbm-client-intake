#!/usr/bin/env bash
# Read, and change nothing: why EspoCRM's "migrate" failed on the rehearsal
# copy. Streamed by scripts/on_crm.sh rehearsal.
#
#   scripts/on_crm.sh rehearsal scripts/rehearsal/read_migrate_failure.sh
#
# Prints the CRM container's own output from its last start (the migrate
# command writes each step, FAIL and the reason there) and the last error
# lines of EspoCRM's log, with anything that looks like a password removed.
set -uo pipefail
cd /var/www/espocrm || exit 1
echo "== 1. The CRM container's output, last 80 lines"
docker logs --tail 80 espocrm 2>&1 | grep -viE 'password|secret|token' | uniq
echo; echo "== 2. EspoCRM's log, last 40 error lines"
f=$(ls -t data/espocrm/persistent/data/logs/espo-*.log 2>/dev/null | head -1)
echo "file: ${f:-none}"
[ -n "$f" ] && grep -E '\.(ERROR|CRITICAL|ALERT|EMERGENCY|WARNING):' "$f" | tail -40 | cut -c1-600 | grep -viE 'password|secret|token'
echo; echo "== 3. Versions the migration sees"
grep -oE "'version'[[:space:]]*=>[[:space:]]*'[^']+'" data/espocrm/persistent/data/config.php data/espocrm/persistent/data/config-internal.php 2>/dev/null
echo; echo "Read only: nothing was changed."
