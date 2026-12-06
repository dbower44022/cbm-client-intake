#!/usr/bin/env bash
# Check the rehearsal copy's first-boot guard, then switch the CRM inside it
# off from the world (prds/espocrm-10-upgrade-plan.md § 8, layer 3).
# Streamed to the COPY by scripts/on_crm.sh — it refuses to run anywhere else.
#
#   scripts/on_crm.sh rehearsal scripts/rehearsal/isolate_copy.sh           # checks only
#   scripts/on_crm.sh rehearsal scripts/rehearsal/isolate_copy.sh --apply   # isolate
#
# Checks (both modes): this is the droplet named crm-rehearsal; Docker and the
# agent are masked and nothing runs; the egress rules are in place; no
# outbound connection can be made. Any failure stops everything.
# --apply then: removes the Server Administration agent; starts Docker (the
# containers come up with their egress dropped); stops the CRM's cron
# container and keeps it stopped; inside the CRM, as the CRM's own code:
# cron switched off, every scheduled job inactive, every email account and
# group email account inactive with SMTP off, system outbound mail emptied,
# webhooks deleted, the site address set to this copy; then marks the copy
# unlocked so later boots no longer mask Docker (the egress rules stay on
# every boot). Production is never touched.
set -uo pipefail
apply=0; [ "${1:-}" = "--apply" ] && apply=1
fail() { echo "STOP: $*"; exit 1; }
ok() { echo "  ok  $*"; }

echo "== Checks on $(hostname)"
[ "$(hostname)" = "crm-rehearsal" ] || fail "this is $(hostname), not crm-rehearsal"
ok "this is crm-rehearsal"
if [ ! -e /root/.rehearsal-unlocked ]; then
  [ "$(systemctl is-enabled docker.service 2>/dev/null)" = "masked" ] || fail "docker is not masked"
  ok "docker masked"
  [ -z "$(pgrep -x dockerd)" ] || fail "dockerd is running"
  ok "dockerd not running"
fi
systemctl is-active -q cbm-agent && fail "the Server Administration agent is running"
ok "agent not running"
grep -q "guard ran" /root/rehearsal-guard.log 2>/dev/null || fail "the first-boot guard never ran"
ok "first-boot guard ran: $(tail -1 /root/rehearsal-guard.log)"
iptables -C DOCKER-USER -o eth0 -j DROP 2>/dev/null || fail "container egress rule missing"
ok "container egress dropped (DOCKER-USER)"
iptables -C OUTPUT -o eth0 -p tcp -m multiport --dports 25,465,587,993,443 -j DROP 2>/dev/null || fail "host egress rule missing"
ok "host mail/IMAP/HTTPS egress dropped"
for t in "smtp.gmail.com 465" "1.1.1.1 443" "1.1.1.1 80" "8.8.8.8 53"; do
  set -- $t
  if timeout 5 bash -c "echo > /dev/tcp/$1/$2" 2>/dev/null; then fail "an outbound connection to $1:$2 succeeded"; fi
done
ok "no outbound connection possible (465, 443, 80, 53 tried)"

[ "$apply" = 1 ] || { echo; echo "CHECKS ONLY: nothing changed. Run again with --apply."; exit 0; }

echo; echo "== Isolating"
for t in iptables ip6tables; do
  $t -C DOCKER-USER -m conntrack --ctstate ESTABLISHED,RELATED -j RETURN 2>/dev/null \
    || $t -I DOCKER-USER -m conntrack --ctstate ESTABLISHED,RELATED -j RETURN
done
ok "replies to inbound connections allowed out (only Doug's address can connect in)"
systemctl disable --now cbm-agent 2>/dev/null; rm -f /etc/systemd/system/cbm-agent.service; systemctl daemon-reload
ok "agent removed"
systemctl unmask docker.service docker.socket containerd.service
systemctl start containerd docker
# The EspoCRM image re-applies ESPOCRM_* settings from the compose file's
# environment on every start (it reset the site address to production's on
# 12-06-26). On the copy, point the site address at the copy itself, and list
# every setting it re-applies, names only.
cd /var/www/espocrm
[ -e docker-compose.yml.pre-isolation ] || cp docker-compose.yml docker-compose.yml.pre-isolation
sed -i -E 's#^([[:space:]]*-?[[:space:]]*ESPOCRM_(CONFIG_)?SITE_URL[=:][[:space:]]*)"?https?://[^"[:space:]]*"?#\1https://198.199.69.54#' docker-compose.yml
grep -qE 'ESPOCRM_(CONFIG_)?SITE_URL[=:][[:space:]]*https://198\.199\.69\.54' docker-compose.yml || fail "could not set ESPOCRM_CONFIG_SITE_URL in the compose file"
ok "compose: ESPOCRM_CONFIG_SITE_URL is the copy's own address"
echo "  settings the image re-applies on start (names only): $(grep -oE 'ESPOCRM_[A-Z_]+' docker-compose.yml | sort -u | tr '\n' ' ')"
docker compose up -d --no-deps espocrm espocrm-websocket espocrm-nginx >/dev/null 2>&1
docker stop espocrm-daemon >/dev/null 2>&1; docker update --restart=no espocrm-daemon >/dev/null 2>&1
ok "docker started; espocrm-daemon (the CRM's cron) stopped and kept stopped"
for i in $(seq 1 30); do
  [ "$(docker inspect -f '{{.State.Health.Status}}' espocrm-db 2>/dev/null)" = "healthy" ] && break; sleep 5
done
docker exec -u www-data -w /var/www/html espocrm php -r '
require "bootstrap.php";
$c = (new \Espo\Core\Application())->getContainer();
$em = $c->getByClass(\Espo\ORM\EntityManager::class);
$w = $c->getByClass(\Espo\Core\InjectableFactory::class)->create(\Espo\Core\Utils\Config\ConfigWriter::class);
$w->set("cronDisabled", true);
$w->set("siteUrl", "https://198.199.69.54");
$w->set("smtpServer", "");
$w->set("smtpUsername", "");
$w->set("smtpPassword", "");
$w->set("outboundEmailFromAddress", "rehearsal@invalid.example");
$w->save();
echo "  ok  config: cron off, site https://198.199.69.54, system SMTP emptied\n";
$n = 0;
foreach ($em->getRDBRepository("ScheduledJob")->find() as $j) { $j->set("status", "Inactive"); $em->saveEntity($j, ["skipHooks" => true]); $n++; }
echo "  ok  $n scheduled jobs inactive\n";
foreach (["InboundEmail", "EmailAccount"] as $et) {
    $n = 0;
    foreach ($em->getRDBRepository($et)->find() as $e) {
        $e->set("status", "Inactive"); if ($e->hasAttribute("useSmtp")) $e->set("useSmtp", false); if ($e->hasAttribute("useImap")) $e->set("useImap", false);
        $em->saveEntity($e, ["skipHooks" => true]); $n++;
    }
    echo "  ok  $n $et inactive, SMTP and IMAP off\n";
}
if ($em->hasRepository("Webhook")) {
    $n = 0; foreach ($em->getRDBRepository("Webhook")->find() as $h) { $em->removeEntity($h); $n++; }
    echo "  ok  $n webhooks deleted\n";
}
echo "  ok  CRM STEP DONE\n";
' 2>&1 | grep -v -E '^(PHP )?(Deprecated|Warning|Notice)' | tee /tmp/isolate-crm.out
grep -q "CRM STEP DONE" /tmp/isolate-crm.out || fail "the CRM step did not finish; the copy stays locked (cron container stopped, egress dropped)"
docker exec -u www-data -w /var/www/html espocrm php command.php clear-cache >/dev/null 2>&1
touch /root/.rehearsal-unlocked
ok "copy unlocked: later boots no longer mask Docker; egress rules still applied on every boot"
echo; docker ps --format '  {{.Names}}  {{.Status}}'
echo; echo "APPLY finished. Production was not touched."
