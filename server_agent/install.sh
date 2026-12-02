#!/usr/bin/env bash
# Install or update the Server Administration agent on this server
# (prds/server-admin-plan.md § 4.5). Served by the application with its own
# address and the agent's checksum filled in; run as root:
#
#   curl -fsSL __APP_URL__/servers/api/agent/install.sh | bash -s -- ENROLLMENT-CODE
#
# With no code, it updates the agent program and keeps the existing
# enrollment. Changes: /opt/cbm-agent, /etc/cbm-agent, /var/lib/cbm-agent,
# /var/backups/cbm-crm and the cbm-agent system service. Undo:
#   systemctl disable --now cbm-agent; rm -rf /opt/cbm-agent /etc/cbm-agent \
#     /var/lib/cbm-agent /etc/systemd/system/cbm-agent.service
# (the database copies in /var/backups/cbm-crm are left for you to keep or remove).
set -euo pipefail

APP_URL="__APP_URL__"
AGENT_SHA256="__AGENT_SHA256__"
CODE="${1:-}"

[ "$(id -u)" -eq 0 ] || { echo "Run this as root." >&2; exit 1; }
command -v python3 >/dev/null || { echo "python3 is not installed on this server." >&2; exit 1; }
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)' \
  || { echo "python3 is older than 3.8." >&2; exit 1; }
command -v docker >/dev/null || { echo "docker is not installed on this server." >&2; exit 1; }

install -d -m 0755 /opt/cbm-agent
install -d -m 0700 /etc/cbm-agent /var/lib/cbm-agent /var/backups/cbm-crm

tmp="$(mktemp)"
curl -fsSL "$APP_URL/servers/api/agent/agent.py" -o "$tmp"
got="$(sha256sum "$tmp" | cut -d' ' -f1)"
if [ "$got" != "$AGENT_SHA256" ]; then
  rm -f "$tmp"
  echo "The agent program did not match its checksum; nothing was installed." >&2
  exit 1
fi
install -m 0755 "$tmp" /opt/cbm-agent/cbm_server_agent.py
rm -f "$tmp"

if [ -n "$CODE" ]; then
  python3 - "$APP_URL" "$CODE" <<'PY'
import json, os, sys
path = "/etc/cbm-agent/agent.json"
cfg = {"app_url": sys.argv[1], "enrollment_code": sys.argv[2]}
fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
with os.fdopen(fd, "w") as fh:
    json.dump(cfg, fh, indent=2)
PY
elif [ ! -f /etc/cbm-agent/agent.json ]; then
  echo "No enrollment code given and this server is not enrolled yet." >&2
  exit 1
fi

if [ ! -f /etc/cbm-agent/actions.conf ]; then
  cat > /etc/cbm-agent/actions.conf <<'CONF'
# The actions the Server Administration page may run on this server
# (prds/server-admin-plan.md, SA8). Delete a line, or put # before it, to
# switch that action off here; the application cannot override this file.
restart_container
clear_cache_rebuild
crm_patch
os_updates
reboot
clean_disk
renew_certificate
fix_upload_owner
CONF
  chmod 0600 /etc/cbm-agent/actions.conf
fi

cat > /etc/systemd/system/cbm-agent.service <<'UNIT'
[Unit]
Description=Server Administration agent (reports this server to the application)
After=network-online.target docker.service
Wants=network-online.target

[Service]
ExecStart=/usr/bin/python3 /opt/cbm-agent/cbm_server_agent.py
Restart=on-failure
RestartSec=30
RestartPreventExitStatus=77 78
Nice=10

[Install]
WantedBy=multi-user.target
UNIT

systemctl daemon-reload
systemctl enable cbm-agent >/dev/null 2>&1
systemctl restart cbm-agent
sleep 3
if systemctl is-active --quiet cbm-agent; then
  echo "The agent is installed and running. This server appears on the Server Administration page within two minutes."
else
  echo "The agent did not start. Its last lines:" >&2
  journalctl -u cbm-agent -n 20 --no-pager >&2
  exit 1
fi
