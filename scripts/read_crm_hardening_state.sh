#!/usr/bin/env bash
# Read, and change nothing: what a CRM server's hardening step needs to know.
# Streamed to the server by scripts/on_crm.sh; nothing is copied there.
#
#   scripts/on_crm.sh production scripts/read_crm_hardening_state.sh
#
# Written 12-06-26 for step 4 of Cleveland production's maintenance (plan A,
# OPEN-ITEMS). Reads: the database's exact version, how the CRM's real-time
# updates reach the browser (port 8080 straight, or through nginx on 443),
# the firewall and SSH settings, the updates still held back, and where the
# CRM's data folder is mounted (the agent reports "data folder not found").
# Prints no password, key or environment variable: the compose file is read
# for its image, port and volume lines only, and config files for their
# webSocket keys only.
set -uo pipefail
cd /var/www/espocrm 2>/dev/null || { echo "STOP: /var/www/espocrm not found"; exit 1; }

h() { printf '\n== %s\n' "$1"; }

h "1. Database"
docker inspect -f 'image {{.Config.Image}}  id {{.Image}}' espocrm-db
docker image inspect -f 'digests {{.RepoDigests}}  created {{.Created}}' "$(docker inspect -f '{{.Image}}' espocrm-db)"
docker exec espocrm-db sh -c 'mariadb --version 2>/dev/null || mysqld --version' 2>&1 | head -1
docker exec espocrm-db sh -c 'echo "MARIADB_VERSION=$MARIADB_VERSION"' 2>&1 | head -1

h "2. Compose file: image, port and volume lines only"
grep -nE '^\s*(image:|ports:|- *"?[0-9.]*:?[0-9]+:[0-9]+"?\s*$|volumes:|- *\./)' docker-compose.yml

h "3. Published ports, per container"
docker ps --format '{{.Names}}  {{.Ports}}'

h "4. How real-time updates reach the browser"
for f in data/espocrm/data/config.php data/espocrm/data/config-internal.php; do
  [ -r "$f" ] && { echo "-- $f"; grep -nE "webSocket|siteUrl" "$f"; }
done
for f in $(docker inspect -f '{{range .Mounts}}{{.Source}} {{end}}' espocrm 2>/dev/null); do
  for c in "$f/data/config.php" "$f/data/config-internal.php" "$f/config.php" "$f/config-internal.php"; do
    [ -r "$c" ] && { echo "-- $c"; grep -nE "webSocket|siteUrl" "$c"; }
  done
done
echo "-- nginx configuration lines naming the websocket or 8080:"
grep -rnE 'websocket|8080|wss|Upgrade' data/nginx 2>/dev/null | grep -v '/ssl/' | head -20
docker exec espocrm-nginx sh -c 'grep -rnE "websocket|8080|Upgrade" /etc/nginx 2>/dev/null' | head -20

h "5. Firewall and SSH"
ufw status verbose 2>&1 | head -20
echo "-- fail2ban: $(systemctl is-active fail2ban 2>/dev/null || echo 'not installed')"
sshd -T 2>/dev/null | grep -E '^(port|permitrootlogin|passwordauthentication|kbdinteractiveauthentication|maxauthtries) '
echo "-- failed SSH sign-ins in the last hour: $(journalctl -u ssh --since '1 hour ago' 2>/dev/null | grep -cE 'Failed|Invalid user')"

h "6. Updates still held back"
apt list --upgradable 2>/dev/null | tail -n +2
echo "-- running kernel $(uname -r); installed: $(ls /boot/vmlinuz-* | sed 's#/boot/vmlinuz-##' | tr '\n' ' ')"

h "7. Where the CRM's files are mounted (agent: data folder not found)"
docker inspect -f '{{range .Mounts}}{{.Type}} {{.Source}} -> {{.Destination}}{{println}}{{end}}' espocrm
ls -ld data/* 2>/dev/null

h "8. Restart policies"
docker inspect -f '{{.Name}} restart={{.HostConfig.RestartPolicy.Name}}' $(docker ps -q)

echo; echo "Read only: nothing was changed."
