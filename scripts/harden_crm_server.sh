#!/usr/bin/env bash
# Harden one CRM server: pin the database image, close the websocket's public
# port, add fail2ban. Streamed to the server by scripts/on_crm.sh; nothing is
# copied there.
#
#   scripts/on_crm.sh production scripts/harden_crm_server.sh           # dry run
#   scripts/on_crm.sh production scripts/harden_crm_server.sh --apply   # change
#
# Written 12-06-26 for step 4 of Cleveland production's maintenance, from what
# scripts/read_crm_hardening_state.sh read there the same day. A dry run (the
# default) checks everything and says what --apply would do; it changes nothing.
#
# 1. The database. Its image is `mariadb:latest`, so a pull would upgrade it
#    to whatever is newest. Pinned to the version it runs now (12.3.2 on
#    Cleveland production): the version tag when that tag is still the image
#    running, else the running image's own digest (mariadb@sha256:…), so the
#    database is never restarted by this script. A later `docker compose up`
#    without --no-deps restarts it once on the same image (seconds).
# 2. Port 8080. nginx already forwards the browser's /wss to the websocket
#    container over Docker's own network, so publishing 8080 to the internet
#    is not needed — unless the CRM tells browsers to connect to :8080
#    directly. The step reads the CRM's webSocketUrl (config file and the
#    container's ESPOCRM_CONFIG_* settings) and STOPS if it names port 8080.
#    Otherwise it removes the "8080:8080" line and recreates only the
#    websocket container (a few seconds; the CRM itself keeps running).
# 3. fail2ban for SSH: bans an address for 10 minutes after 5 failed sign-ins.
#    Sign-in is key-only here, so this cuts the log noise and load, it does not
#    close a hole.
#
# Undo:
#   cd /var/www/espocrm && cp docker-compose.yml.pre-hardening docker-compose.yml
#   docker compose up -d --no-deps espocrm-websocket   # puts 8080 back
#   apt-get remove -y fail2ban
set -euo pipefail
apply=0; [ "${1:-}" = "--apply" ] && apply=1
cd /var/www/espocrm
say() { printf '%s\n' "$*"; }
mode() { [ "$apply" = 1 ] && echo "APPLY" || echo "DRY RUN"; }
say "== $(mode) on $(hostname) at $(date -u '+%Y-%m-%d %H:%M UTC')"

[ "$apply" = 1 ] && [ ! -e docker-compose.yml.pre-hardening ] && cp docker-compose.yml docker-compose.yml.pre-hardening

# --- 1. the database ------------------------------------------------------
say ""; say "== 1. Pin the database image"
running_id="$(docker inspect -f '{{.Image}}' espocrm-db)"
ver="$(docker exec espocrm-db sh -c 'echo "$MARIADB_VERSION"' </dev/null | sed -E 's/^[0-9]+://; s/\+.*$//')"
cur="$(grep -oE 'image:[[:space:]]*mariadb:[^[:space:]]+' docker-compose.yml | head -1 | sed -E 's/.*mariadb://' || true)"
pinned_digest="$(grep -oE 'mariadb@sha256:[0-9a-f]+' docker-compose.yml | head -1 || true)"
[ -n "$pinned_digest" ] && cur="$ver"
say "running MariaDB $ver (image id ${running_id:7:12}); compose says ${pinned_digest:-mariadb:$cur}"
if [ -z "$ver" ]; then
  say "STOP step 1: the running version could not be read; nothing changed."
elif [ "$cur" = "$ver" ]; then
  say "already pinned to $ver; nothing to do."
else
  docker pull -q "mariadb:$ver" >/dev/null || { say "STOP step 1: mariadb:$ver could not be pulled; nothing changed."; ver=""; }
  if [ -n "$ver" ]; then
    pulled_id="$(docker image inspect -f '{{.Id}}' "mariadb:$ver")"
    pin="mariadb:$ver"
    if [ "$pulled_id" != "$running_id" ]; then
      # The tag has been rebuilt since this server pulled it. Pin the exact
      # image that is running, by its digest, so nothing is restarted now.
      digest="$(docker image inspect -f '{{range .RepoDigests}}{{println .}}{{end}}' "$running_id" | grep '^mariadb@' | head -1)"
      if [ -z "$digest" ]; then
        say "STOP step 1: mariadb:$ver is a different build and the running image has no digest; nothing changed."
        pin=""
      else
        say "mariadb:$ver is a newer build of the same version; pinning the running image instead: $digest"
        pin="$digest"
      fi
    fi
    if [ -z "$pin" ]; then
      :
    elif [ "$apply" = 1 ]; then
      sed -i -E "s#^([[:space:]]*image:[[:space:]]*)mariadb:latest[[:space:]]*\$#\1$pin#" docker-compose.yml
      grep -qF "image: $pin" docker-compose.yml \
        && say "compose now says $pin — the same image, so the database was NOT restarted." \
        || { say "STOP: the image line was not changed as expected; restoring the compose file."; cp docker-compose.yml.pre-hardening docker-compose.yml; exit 1; }
    else
      say "would change compose to $pin (identical image: no restart)."
    fi
  fi
fi

# --- 2. port 8080 ---------------------------------------------------------
say ""; say "== 2. Close the websocket's public port 8080"
# The CRM's config, found through the espocrm container's mount of its data
# folder: EspoCRM 10's layout keeps it in data/espocrm/persistent/data, the
# 9.3 layout in data/espocrm/data (read wrong on Boston 12-07-26, which left
# this check blind). Every command that could read standard input has it
# closed: this script IS standard input (on_crm.sh streams it). Stop if it cannot be read: the check below depends on it.
data_src="$(docker inspect -f '{{range .Mounts}}{{if eq .Destination "/var/www/html/data"}}{{.Source}}{{end}}{{end}}' espocrm </dev/null 2>/dev/null)"
cfg="${data_src:+$data_src/config.php}"
[ -r "${cfg:-}" ] || cfg="data/espocrm/data/config.php"
[ -r "$cfg" ] || { say "STOP: the CRM's config.php was not found; nothing changed."; exit 1; }
say "config file: $cfg"
url_cfg="$(grep -oE "'webSocketUrl'[^,]*" "$cfg" 2>/dev/null || true)"
use_cfg="$(grep -oE "'useWebSocket'[^,]*" "$cfg" 2>/dev/null || true)"
env_ws="$(docker inspect -f '{{range .Config.Env}}{{println .}}{{end}}' espocrm | grep -E '^ESPOCRM_CONFIG_(USE_WEB_SOCKET|WEB_SOCKET_URL)=' || true)"
say "config: ${use_cfg:-useWebSocket not set} | ${url_cfg:-webSocketUrl not set}"
say "container settings: ${env_ws:-none}"
if printf '%s\n%s\n' "$url_cfg" "$env_ws" | grep -q ':8080'; then
  say "STOP step 2: the CRM tells browsers to use port 8080 directly; closing it would"
  say "  break real-time updates. Change webSocketUrl to wss://<host>/wss first. Nothing changed."
elif ! grep -qE '^[[:space:]]*-[[:space:]]*"?8080:8080"?[[:space:]]*$' docker-compose.yml; then
  say "8080 is not published in the compose file; nothing to do."
elif [ "$apply" = 1 ]; then
  # Drop the 8080 line, then a "ports:" key left with no entries under it.
  python3 - <<'PY'
import re
p = "docker-compose.yml"
lines = open(p, encoding="utf-8").read().split("\n")
out = [l for l in lines if not re.match(r'^\s*-\s*"?8080:8080"?\s*$', l)]
clean = []
for i, l in enumerate(out):
    if re.match(r'^\s*ports:\s*$', l):
        nxt = next((x for x in out[i + 1:] if x.strip()), "")
        if not nxt.lstrip().startswith("-"):
            continue
    clean.append(l)
open(p, "w", encoding="utf-8").write("\n".join(clean))
PY
  docker compose config -q </dev/null || { say "STOP: the compose file no longer parses; restoring it."; cp docker-compose.yml.pre-hardening docker-compose.yml; exit 1; }
  # --no-deps: the database line changed in step 1, and without it compose
  # would recreate the database too.
  docker compose up -d --no-deps espocrm-websocket </dev/null
  sleep 3
  say "websocket now: $(docker ps --filter name=^espocrm-websocket$ --format '{{.Status}} {{.Ports}}')"
else
  say "would remove \"8080:8080\" and recreate espocrm-websocket only."
fi

# --- 3. fail2ban ----------------------------------------------------------
say ""; say "== 3. fail2ban for SSH"
# Ubuntu 24.04 names the unit ssh.service, not sshd.service, so fail2ban's own
# journal match (_SYSTEMD_UNIT=sshd.service) sees nothing there: match on the
# process name instead. Found on Cleveland production 12-06-26.
jail='[sshd]
enabled = true
backend = systemd
journalmatch = _COMM=sshd
maxretry = 5
findtime = 10m
bantime = 10m'
jf=/etc/fail2ban/jail.d/cbm-sshd.local
if systemctl is-active -q fail2ban 2>/dev/null && [ "$(cat "$jf" 2>/dev/null)" = "$jail" ]; then
  say "already running with this jail; nothing to do."
elif [ "$apply" = 1 ]; then
  command -v fail2ban-client >/dev/null || DEBIAN_FRONTEND=noninteractive apt-get install -y -q fail2ban </dev/null >/dev/null
  printf '%s\n' "$jail" > "$jf"
  systemctl enable -q --now fail2ban
  systemctl restart fail2ban
  sleep 2
  fail2ban-client status sshd | sed -n '1,6p'
else
  say "would install fail2ban (if missing) and write $jf: 5 failures in 10 minutes, banned 10 minutes."
fi

say ""; say "== CRM check"
site="$(grep -oE "'siteUrl' => '[^']+'" "$cfg" | sed -E "s/.*'(https?:[^']+)'/\1/")"
say "$site/api/v1/App/user answers: $(curl -s -m 15 -o /dev/null -w '%{http_code}' "$site/api/v1/App/user") (401 = the CRM is up)"
say "$(mode) finished."
