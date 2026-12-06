#!/usr/bin/env bash
# Read, and change nothing: is EspoCRM's Google Integration add-on in use?
# Streamed to the server by scripts/on_crm.sh; nothing is copied there.
#
#   scripts/on_crm.sh production scripts/read_google_integration_use.sh
#
# Written 12-06-26 for prds/espocrm-10-upgrade-plan.md (Doug: "Do we still
# need the google integration?"). Our applications reach Google Calendar,
# Gmail and Drive themselves; the add-on is EspoCRM's own calendar and
# contacts sync and Google sign-in for email accounts. Reads whether the
# integration is switched on, which users have connected a Google account
# and which of its parts each uses, and how many records it has touched.
# Prints names and on/off flags only: no token, secret or address.
set -uo pipefail
docker exec -u www-data -w /var/www/html espocrm php -r '
require "bootstrap.php";
$c = (new \Espo\Core\Application())->getContainer();
$em = $c->getByClass(\Espo\ORM\EntityManager::class);
$md = $c->getByClass(\Espo\Core\Utils\Metadata::class);
$flags = function ($v) {
    $v = is_object($v) ? json_decode(json_encode($v), true) : ($v ?: []);
    $out = [];
    foreach ($v as $k => $x) {
        if (is_bool($x) && preg_match("/enabled|sync|direction|calendar|contacts|gmail|monitored/i", $k)) {
            $out[] = "$k=" . ($x ? "on" : "off");
        }
    }
    return implode(" ", $out);
};

echo "== 1. The Google integration (Administration > Integrations > Google)\n";
$i = $em->getEntityById("Integration", "Google");
echo $i ? "enabled: " . ($i->get("enabled") ? "yes" : "no") . "\n" : "no Integration record\n";

echo "\n== 2. Users who connected a Google account (Preferences > External Accounts)\n";
$n = 0;
foreach ($em->getRDBRepository("ExternalAccount")->where(["id*" => "Google__%"])->find() as $a) {
    $uid = substr($a->getId(), 8);
    $u = $em->getEntityById("User", $uid);
    echo "  ", $u ? $u->get("userName") : $uid, " | enabled ", ($a->get("enabled") ? "yes" : "no"), " | ", $flags($a->get("data")), "\n";
    $n++;
}
echo $n ? "  $n connected\n" : "  none\n";

echo "\n== 3. Records the add-on has touched\n";
foreach (["Meeting", "Call", "CSession", "CEvent", "Contact"] as $et) {
    if (!$md->get(["entityDefs", $et])) continue;
    foreach (["googleCalendarEventId", "googleContactId", "googleCalendarId"] as $f) {
        if (!$md->get(["entityDefs", $et, "fields", $f]) && !$md->get(["entityDefs", $et, "attributes", $f])) continue;
        $all = $em->getRDBRepository($et)->where([$f . "!=" => null])->count();
        $recent = $em->getRDBRepository($et)->where([$f . "!=" => null, "modifiedAt>=" => date("Y-m-d H:i:s", time() - 90 * 86400)])->count();
        echo "  $et.$f set on $all records, $recent changed in the last 90 days\n";
    }
}
foreach (["GoogleCalendar", "GoogleCalendarUser", "GoogleContactsGroup"] as $et) {
    if ($md->get(["entityDefs", $et])) {
        echo "  $et: ", $em->getRDBRepository($et)->count(), " records\n";
    }
}

echo "\n== 4. Email accounts signing in through Google\n";
foreach (["InboundEmail", "EmailAccount"] as $et) {
    $m = 0;
    foreach ($em->getRDBRepository($et)->find() as $e) {
        $via = [];
        foreach (["useImap", "useSmtp", "status"] as $f) { $v = $e->get($f); if ($v !== null) $via[] = "$f=" . (is_bool($v) ? ($v ? "on" : "off") : $v); }
        $oauth = $e->get("oAuthProviderId") ?: $e->get("securityOAuth") ?: null;
        $ext = $em->getEntityById("ExternalAccount", "GoogleMail__" . $e->getId());
        if ($oauth || $ext) {
            echo "  $et ", $e->get("name"), " | ", implode(" ", $via), " | ", $ext ? "Google Integration sign-in" : "core OAuth provider", "\n";
            $m++;
        }
    }
    echo "  $et: ", $m ? "$m through Google" : "none through Google", "\n";
}
echo "\nRead only: nothing was changed.\n";
' 2>&1 | grep -v -E '^(PHP )?(Deprecated|Warning|Notice)'
