#!/usr/bin/env bash
# Read, and change nothing: what would removing EspoCRM's Google Integration
# add-on touch? Streamed to the server by scripts/on_crm.sh.
#
#   scripts/on_crm.sh production scripts/read_google_addon_removal_impact.sh
#
# Written 12-06-26 for prds/espocrm-10-upgrade-plan.md. Reads (1) where
# CSession.googleCalendarEventId — our applications' own calendar field — is
# defined: in our custom metadata, the add-on's, or both; (2) every field the
# add-on's metadata adds to an entity; (3) how the group email account
# "Cleveland Business Mentors" sends mail, and whether its Google sign-in
# record is live. Prints host names, ports and on/off flags; never a password,
# token or user name.
set -uo pipefail
cd /var/www/espocrm/data/espocrm || { echo "STOP: CRM folder not found"; exit 1; }

echo "== 1. Where CSession.googleCalendarEventId is defined"
f=custom/Espo/Custom/Resources/metadata/entityDefs/CSession.json
grep -q '"googleCalendarEventId"' "$f" && echo "our custom metadata ($f): yes" || echo "our custom metadata: NO"
grep -rl '"googleCalendarEventId"' custom/Espo/Modules/Google 2>/dev/null | sed 's#^#add-on file: #'

echo; echo "== 2. Fields the add-on adds to entities"
for j in custom/Espo/Modules/Google/Resources/metadata/entityDefs/*.json; do
  [ -e "$j" ] || continue
  printf '%s: %s\n' "$(basename "$j" .json)" "$(grep -oE '"[a-zA-Z]+": *\{ *"type"' "$j" | grep -oE '^"[a-zA-Z]+"' | tr -d '"' | tr '\n' ' ')"
done
grep -rl 'Event' custom/Espo/Modules/Google/Resources/metadata/app 2>/dev/null | head -3

echo; echo "== 3. How the group email account sends"
docker exec -u www-data -w /var/www/html espocrm php -r '
require "bootstrap.php";
$em = (new \Espo\Core\Application())->getContainer()->getByClass(\Espo\ORM\EntityManager::class);
foreach ($em->getRDBRepository("InboundEmail")->find() as $e) {
    echo $e->get("name"), "\n";
    foreach (["useImap", "useSmtp", "smtpHost", "smtpPort", "smtpSecurity", "smtpAuth", "smtpAuthMechanism", "status", "fromName"] as $k) {
        $v = $e->get($k); echo "  $k: ", is_bool($v) ? ($v ? "on" : "off") : var_export($v, true), "\n";
    }
    echo "  smtpPassword set: ", ($e->get("smtpPassword") ? "yes" : "no"), "\n";
    $x = $em->getEntityById("ExternalAccount", "GoogleMail__" . $e->getId());
    if ($x) {
        $d = $x->get("data"); $d = is_object($d) ? json_decode(json_encode($d), true) : ($d ?: []);
        echo "  Google sign-in record: enabled ", ($x->get("enabled") ? "yes" : "no"),
             ", has token ", (!empty($d["accessToken"]) || !empty($d["refreshToken"]) ? "yes" : "no"),
             ", created ", $x->get("createdAt") ?: "?", "\n";
    }
}
$s = (new \Espo\Core\Application())->getContainer()->getByClass(\Espo\Core\Utils\Config::class);
echo "\nsystem SMTP (Administration > Outbound Emails): host ", var_export($s->get("smtpServer"), true),
     ", port ", var_export($s->get("smtpPort"), true), ", auth ", var_export($s->get("smtpAuth"), true),
     ", mechanism ", var_export($s->get("smtpAuthMechanism"), true), "\n";
' 2>&1 | grep -v -E '^(PHP )?(Deprecated|Warning|Notice)'
echo; echo "Read only: nothing was changed."
