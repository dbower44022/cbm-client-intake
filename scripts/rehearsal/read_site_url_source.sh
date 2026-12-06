#!/usr/bin/env bash
# Read, and change nothing: where the rehearsal copy's EspoCRM site address
# comes from. Streamed by scripts/on_crm.sh rehearsal.
#
#   scripts/on_crm.sh rehearsal scripts/rehearsal/read_site_url_source.sh
#
# Prints only lines naming SITE_URL or an env file, and the names (not values)
# of the ESPOCRM_* settings the running CRM container was given.
set -uo pipefail
cd /var/www/espocrm || exit 1
echo "== files in /var/www/espocrm: $(ls -A | tr '\n' ' ')"
echo; echo "== lines naming SITE_URL or env_file, in every file here (not data/)"
grep -rnE 'SITE_URL|env_file' --exclude-dir=data . 2>/dev/null | cut -c1-200
echo; echo "== the running espocrm container's ESPOCRM_* settings (names), and its site address"
docker inspect -f '{{range .Config.Env}}{{println .}}{{end}}' espocrm | grep -oE '^ESPOCRM_[A-Z_]+' | tr '\n' ' '; echo
docker inspect -f '{{range .Config.Env}}{{println .}}{{end}}' espocrm | grep -E '^ESPOCRM_SITE_URL='
echo; echo "Read only: nothing was changed."
